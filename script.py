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

# Configuration
class Settings:
    def __init__(self) -> None:
        self.access_token = ""

class DownloadRecord:
    def __init__(self, id, updated_at) -> None:
        self.id = id
        self.updated_at: datetime.datetime = updated_at

    @classmethod
    def of(cls, data):
        return DownloadRecord(data['id'], iso_to_datetime(data['updated_at']))

    def serialise(self):
        return {'id': self.id, 'updated_at':self.updated_at}


# Buffer that is serialised for saving
class Buffer:
    def __init__(self, successful_retrieves, courses):
        # list of downloaded course files
        self.successful_retrieves: dict[str, DownloadRecord] = successful_retrieves

        # list of courses to sync with Canvas
        self.courses = courses

    @classmethod
    def of(cls, data):
        # load from json data
        successful_retrieves: dict[str, DownloadRecord] = {}
        records: list[DownloadRecord] = [DownloadRecord.of(retrieve) for retrieve in data['successful_retrieves']]
        for record in records:
            successful_retrieves[record.id] = record
        courses = data['courses']
        return Buffer(successful_retrieves, courses)
    
    def serialise(self):
        # returns json string
        return {
                "courses": self.courses,
                "successful_retrieves": [record.serialise() for record in self.successful_retrieves.values()]
            }

# Class for saving
class Saver:
    def __init__(self) -> None:
        pass

    def save(self, buffer: Buffer):
        # save buffer
        with open(DATA, 'w') as f:
            json.dump(buffer.serialise, f)


    def load(self) -> Buffer:
        with open(DATA, 'r') as f:
            data = json.load(f)
            return Buffer.of(data)


class CanvasFileObject:
    def __init__(self, id, display_name, created_at, url, updated_at, locked, hidden, locked_for_user) -> None:
        self.created_at = self.created_at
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
access_token = os.getenv("ACCESS_TOKEN")
headers = {"Authorization": f"Bearer {access_token}"}
params = {"per_page": "9999"}
if len(sys.argv) < 2:
    print("Not enough arguments. Usage: python script.py [No. of days prior]")
    sys.exit()
days_prior = int(sys.argv[1])

def fetch(url):
    access_token = os.getenv("ACCESS_TOKEN")
    headers = {"Authorization": f"Bearer {access_token}"}
    params = {"per_page": "9999"}   
    return requests.get(url, headers=headers, params=params)

def iso_to_datetime(iso_string: str) -> datetime.datetime:
    return datetime.datetime.fromisoformat(iso_string)

def local_to_utc(local_datetime: datetime.datetime) -> datetime.datetime:
    return local_datetime.astimezone(tz=datetime.timezone.utc)

def utc_to_local(utc_datetime: datetime.datetime) -> datetime.datetime:
    return utc_datetime.replace(tzinfo=datetime.timezone.utc).astimezone(tz=None)


if len(sys.argv) < 2:
    print("Not enough arguments. Usage: python script.py [No. of days prior]")
    sys.exit()
days_prior = int(sys.argv[1])



# datetime.datetime.now() without arguments functions like datetime.today() which returns the current local date and time, with tzinfo None.
local = datetime.datetime.combine(datetime.datetime.now(), datetime.time.min) - datetime.timedelta(days=days_prior)

# astimezone return a datetime object with new tzinfo attribute tz, adjusting the date and time data so the result is the same UTC time as self, but in tz’s local time.
last_retrieved = local_to_utc(local)

Path(DOWNLOAD_DIRECTORY).mkdir(parents=True, exist_ok=True)
files = []

saver = Saver()

buffer = saver.load()

metrics = Metrics()


print(f"Retrieving files from {local.strftime(DATETIME_FORMAT)} onwards\n")
all_successful = True
for course in buffer.courses:
    print(f"==={course['course_code']}===")
    url = f"https://canvas.nus.edu.sg/api/v1/courses/{course['id']}/files"
    response = fetch(url)
    if not response.ok:
        print(f"Error: Failed to retrieve files for {course['course_code']}")
        all_successful = False
        print(response.text)
    try:
        files: list[CanvasFileObject] = [CanvasFileObject.of(file_data) for file_data in json.loads(response.text)]
    except:
        print(f"Error: Failed to load files for {course['course_code']}")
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
                response = requests.get(file.url)
                print(f"Downloading '{filename}'... ", end='')
                with open(os.path.join(DOWNLOAD_DIRECTORY, filename), 'wb') as f:
                    f.write(response.content) 
                buffer.successful_retrieves[file.id] = DownloadRecord(file.id, file.updated_at)
                metrics.file_downloaded_count += 1
                print("Downloaded ✅")

        except Exception as e:
            print(f"Error: Trouble loading a file for {course['course_code']}")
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

