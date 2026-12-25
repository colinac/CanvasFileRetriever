import requests
from dotenv import load_dotenv
import os
import json
import datetime
from pathlib import Path
import sys


load_dotenv()

DOWNLOAD_DIRECTORY = "downloads"
DATA = 'data.json'
DATETIME_FORMAT = '%A, %d %b %Y %I:%M %p'


# Metrics
class Metrics:
    def __init__(self):
        self.file_locked_count = 0
        self.file_updated_count = 0
        self.file_downloaded_count = 0

class DownloadRecord:
    def __init__(self, id, updated_at) -> None:
        self.id = id
        self.updated_at: datetime.datetime = updated_at


        # self.folder_saved_to
        # self.folder # store data of CanvasFileObject for accounting

    @classmethod
    def of(cls, data):
        return DownloadRecord(data['id'], iso_to_datetime(data['updated_at']))

    def serialise(self):
        updated_at = self.updated_at.isoformat()
        if updated_at.endswith("+00:00"):
            updated_at = updated_at[:-6] + "Z"
        return {'id': self.id, 'updated_at': updated_at}


class Settings:
    def __init__(self, courses: list["CanvasCourseObject"]) -> None:
        self.courses = courses

    @classmethod
    def of(cls, data):
        courses = [
            CanvasCourseObject(course['id'], course['course_code'])
            for course in data.get('courses', [])
        ]
        return Settings(courses)

    def serialise(self):
        return {"courses": [course.serialise() for course in self.courses]}

# Buffer that is serialised for saving
class Buffer:
    def __init__(self, successful_retrieves, settings):
        # list of downloaded course files
        self.successful_retrieves: dict[str, DownloadRecord] = successful_retrieves

        self.settings: Settings = settings

    @classmethod
    def of(cls, data):
        # load from json data
        successful_retrieves: dict[str, DownloadRecord] = {}
        records: list[DownloadRecord] = [DownloadRecord.of(retrieve) for retrieve in data['successful_retrieves']]
        for record in records:
            successful_retrieves[record.id] = record
        settings = Settings.of(data.get('settings', data))
        return Buffer(successful_retrieves, settings)
    
    def serialise(self):
        # returns json string
        return {
                "settings": self.settings.serialise(),
                "successful_retrieves": [record.serialise() for record in self.successful_retrieves.values()]
            }

# Class for saving
class Saver:
    def __init__(self) -> None:
        pass

    def save(self, buffer: Buffer):
        # save buffer
        with open(DATA, 'w') as f:
            json.dump(buffer.serialise(), f)

    def load(self) -> Buffer:
        try:
            with open(DATA, 'r') as f:
                data = json.load(f)
        except FileNotFoundError:
            return Buffer({}, Settings([]))
        return Buffer.of(data)


class CanvasFileObject:
    def __init__(self, id, display_name, created_at, url, updated_at, locked, hidden, locked_for_user) -> None:
        self.id = id
        self.display_name = display_name
        self.created_at: datetime.datetime = created_at
        self.url = url
        self.updated_at: datetime.datetime = updated_at 
        self.locked = locked
        self.hidden = hidden
        self.locked_for_user = locked_for_user

    @classmethod
    def of(cls, data):
        # created_at, updated_at from api are iso strings. to convert*
        return CanvasFileObject(data['id'], data['display_name'], iso_to_datetime(data['created_at']), data['url'], iso_to_datetime(data['updated_at']), data['locked'], data['hidden'], data['locked_for_user'])

class CanvasCourseObject:
    def __init__(self, course_id, course_code) -> None:
        self.course_id = course_id
        self.course_code = course_code

    def serialise(self):
        return {"id": self.course_id, "course_code": self.course_code}



def iso_to_datetime(iso_string: str) -> datetime.datetime:
    return datetime.datetime.fromisoformat(iso_string)

def local_to_utc(local_datetime: datetime.datetime) -> datetime.datetime:
    return local_datetime.astimezone(tz=datetime.timezone.utc)

def utc_to_local(utc_datetime: datetime.datetime) -> datetime.datetime:
    return utc_datetime.replace(tzinfo=datetime.timezone.utc).astimezone(tz=None)

def setup():
    print("Setup:")
    print()
    access_token = os.getenv("ACCESS_TOKEN")
    # check validity of access_token with url
    if access_token:
        headers = {"Authorization": f"Bearer {access_token}"}
        response = requests.get("https://canvas.nus.edu.sg/api/v1/courses", headers=headers)

    if not access_token or (access_token and not response.ok):
        access_token = input("Input Canvas LMS access token:").strip()
        if not access_token:
            raise ValueError("A Canvas LMS access token is required for setup.")
        
        with open('.env', 'w') as f:
            f.write(f'ACCESS_TOKEN={access_token}')
        os.environ["ACCESS_TOKEN"] = access_token

    buffer = Saver().load()
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"per_page": "9999"}
    response = requests.get("https://canvas.nus.edu.sg/api/v1/courses", params=params, headers=headers)

    if not response.ok:
        raise requests.HTTPError(
            f"Failed to retrieve Canvas courses: {response.status_code} {response.text}"
        )

    raw_courses = response.json()
    if not isinstance(raw_courses, list):
        raise ValueError("Canvas returned an invalid course list.")

    available_courses = []
    for course_data in raw_courses:
        if not course_data.get('id') or not course_data.get('course_code'):
            continue
        available_courses.append(
            (
                CanvasCourseObject(course_data['id'], course_data['course_code']),
                course_data.get('name') or "(unnamed course)",
            )
        )

    print("Available courses:")
    for course, name in available_courses:
        print(f"> {course.course_code}: {name}")

    by_code = {}
    for course, name in available_courses:
        by_code.setdefault(course.course_code.casefold(), []).append((course, name))

    print()
    while True:
        entered_codes = input("Enter all preferred course codes separated by commas (e.g 'cs1231, cs2030, ...') to specify courses to fetch from (input is case-insensitive):").split(',')
        course_codes = []
        seen_codes = set()
        for code in entered_codes:
            normalized_code = code.strip()
            normalized_key = normalized_code.casefold()
            if normalized_key and normalized_key not in seen_codes:
                seen_codes.add(normalized_key)
                course_codes.append(normalized_code)

        if not course_codes:
            print("Enter at least one course code.")
            continue

        invalid_codes = [
            code for code in course_codes if code.casefold() not in by_code
        ]
        if invalid_codes:
            print(f"Unknown course code(s): {', '.join(invalid_codes)}")
            continue

        selected_courses = []
        for code in course_codes:
            matches = by_code[code.casefold()]
            if len(matches) == 1:
                selected_courses.append(matches[0][0])
                continue

            print(f"Course code '{code}' matches multiple courses:")
            for course, name in matches:
                print(f"- ID {course.course_id}: {course.course_code}: {name}")

            course_ids = {str(course.course_id): course for course, _ in matches}
            while True:
                selected_id = input("Enter the Canvas course ID to select:").strip()
                if selected_id in course_ids:
                    selected_courses.append(course_ids[selected_id])
                    break
                print("That ID is not one of the listed matches.")

        buffer.settings.courses = selected_courses
        Saver().save(buffer)
        print()
        print(f"Your preference for fetching from {', '.join([course.course_code for course in buffer.settings.courses])} has been saved in data.json.")
        print("To reconfigure, re-run setup.")
        return
    
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--setup":
        if len(sys.argv) != 2:
            print("Usage: python script.py --setup")
            sys.exit(2)
        try:
            setup()
        except (OSError, ValueError, requests.RequestException) as error:
            print(f"Error during setup: {error}")
            print("Re-run setup to try again.")
            sys.exit(1)
        sys.exit()

    if len(sys.argv) < 2:
        print("Usage: python script.py <number of days prior> | --setup")
        sys.exit(2)


    access_token = os.getenv("ACCESS_TOKEN")
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"per_page": "9999"}
    days_prior = int(sys.argv[1])



    # datetime.datetime.now() without arguments functions like datetime.today() which returns the current local date and time, with tzinfo None.
    local = datetime.datetime.combine(datetime.datetime.now(), datetime.time.min) - datetime.timedelta(days=days_prior)

    # astimezone return a datetime object with new tzinfo attribute tz, adjusting the date and time data so the result is the same UTC time as self, but in tz’s local time.
    last_retrieved = local_to_utc(local)

    Path(DOWNLOAD_DIRECTORY).mkdir(parents=True, exist_ok=True)
    files = []

    saver = Saver()

    buffer = saver.load()
    if not buffer.settings.courses:
        print("No course preferences are saved. Run `python script.py --setup` first.")
        sys.exit(1)

    metrics = Metrics()


    print(f"Retrieving files from {local.strftime(DATETIME_FORMAT)} onwards for courses {', '.join([course.course_code for course in buffer.settings.courses])}\n")
    all_successful = True

    for course in buffer.settings.courses:
        print(f"==={course.course_code}===")
        url = f"https://canvas.nus.edu.sg/api/v1/courses/{course.course_id}/files"
        response = requests.get(url, headers=headers, params=params)
        if not response.ok:
            print(f"Error: Failed to retrieve files for {course.course_code}")
            all_successful = False
            print(response.text)
        try:
            files: list[CanvasFileObject] = [CanvasFileObject.of(file_data) for file_data in json.loads(response.text)]
        except Exception as e:
            print(f"Error: Failed to load files for {course.course_code}.")
            print(f"Debug: {e}")
            all_successful = False
        # retrieve files
        files_retrieved = False
        for file in files:
            try:        
                filename = file.display_name
                filepath = Path(os.path.join(DOWNLOAD_DIRECTORY, filename))

                if file.created_at >= last_retrieved:
                    files_retrieved = True
                    if (file.locked or file.hidden or file.locked_for_user):
                        print(f"⚠️ '{filename}' is locked or hidden.")
                        metrics.file_locked_count += 1
                        continue
                    if file.id in buffer.successful_retrieves and file.updated_at <= buffer.successful_retrieves[file.id].updated_at:
                        print(f"⏭️ '{filename}' downloaded before. Skipping...")
                        continue
                    if file.id in buffer.successful_retrieves and file.updated_at > buffer.successful_retrieves[file.id].updated_at:
                        print(f"❗Updates were made to {filename} since {utc_to_local(buffer.successful_retrieves[file.id].updated_at).strftime(DATETIME_FORMAT)} at {utc_to_local(file.updated_at).strftime(DATETIME_FORMAT)}.")
                        metrics.file_updated_count += 1
                    # download file
                    response = requests.get(file.url, headers=headers)
                    print(f"Downloading '{filename}'... ", end='')
                    with open(os.path.join(DOWNLOAD_DIRECTORY, filename), 'wb') as f:
                        f.write(response.content) 
                    buffer.successful_retrieves[file.id] = DownloadRecord(file.id, file.updated_at)
                    metrics.file_downloaded_count += 1
                    print("Downloaded ✅")

            except Exception as e:
                print(f"Error: Trouble loading a file for {course.course_code}")
                print("Exception:", e)
                all_successful = False
        if not files_retrieved:
            print(f"No files to retrieve")
        print("")

    print(f"{metrics.file_locked_count} file(s) locked.")
    print(f"{metrics.file_updated_count} file(s) updated.")
    print(f"{metrics.file_downloaded_count} file(s) downloaded.")
    print("Note: All files downloaded by this utility will be excluded from future runs.")

    saver.save(buffer)


