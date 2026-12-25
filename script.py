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

access_token = os.getenv("ACCESS_TOKEN")
headers = {"Authorization": f"Bearer {access_token}"}
params = {"per_page": "9999"}
if len(sys.argv) < 2:
    print("Not enough arguments. Usage: python script.py [No. of days prior]")
    sys.exit()
days_prior = int(sys.argv[1])

def local_to_utc(local_datetime: datetime.datetime) -> datetime.datetime:
    return local_datetime.astimezone(tz=datetime.timezone.utc)

def utc_to_local(utc_datetime: datetime.datetime) -> datetime.datetime:
    return utc_datetime.replace(tzinfo=datetime.timezone.utc).astimezone(tz=None)

# datetime.datetime.now() without arguments functions like datetime.today() which returns the current local date and time, with tzinfo None.
local = datetime.datetime.combine(datetime.datetime.now(), datetime.time.min) - datetime.timedelta(days=days_prior)

# astimezone return a datetime object with new tzinfo attribute tz, adjusting the date and time data so the result is the same UTC time as self, but in tz’s local time.
last_retrieved = local_to_utc(local)

Path(DOWNLOAD_DIRECTORY).mkdir(parents=True, exist_ok=True)
files = []
file_downloaded_count = 0
file_locked_count = 0
file_updated_count = 0
with open(DATA, 'r') as f:
    data = json.load(f)
    successfully_downloaded_before = {}
    for retrieve in data['successful_retrieves']:
        successfully_downloaded_before[retrieve['id']] = retrieve
    courses = data['courses']
print(f"Retrieving files from {local.strftime(DATETIME_FORMAT)} onwards\n")
all_successful = True
for course in courses:
    print(f"==={course['course_code']}===")
    url = f"https://canvas.nus.edu.sg/api/v1/courses/{course['id']}/files"
    response = requests.get(url, headers=headers, params=params)
    if not response.ok:
        print(f"Error: Failed to retrieve files for {course['course_code']}")
        all_successful = False
        print(response.text)

    try:
        files = json.loads(response.text)
    except:
        print(f"Error: Failed to load files for {course['course_code']}")
        all_successful = False
    # retrieve files
    files_retrieved = False
    for file in files:
        try:        
            filename = file['display_name']
            filepath = Path(os.path.join(DOWNLOAD_DIRECTORY, filename))

            if datetime.datetime.fromisoformat(file['created_at']) >= last_retrieved:
                files_retrieved = True
                if (file['locked'] or file['hidden'] or file['locked_for_user']):
                    print(f"⚠️ '{filename}' is locked or hidden.")
                    file_locked_count += 1
                    continue
                if file['id'] in successfully_downloaded_before and datetime.datetime.fromisoformat(file['updated_at']) <= datetime.datetime.fromisoformat(successfully_downloaded_before[file['id']]['updated_at']):
                    print(f"⏭️ '{filename}' downloaded before. Skipping...")
                    continue
                if file['id'] in successfully_downloaded_before and datetime.datetime.fromisoformat(file['updated_at']) > datetime.datetime.fromisoformat(successfully_downloaded_before[file['id']]['updated_at']):
                    print(f"❗Updates were made to {filename} since {utc_to_local(datetime.datetime.fromisoformat(successfully_downloaded_before[file['id']]['updated_at'])).strftime(DATETIME_FORMAT)} at {utc_to_local(datetime.datetime.fromisoformat(file['updated_at'])).strftime(DATETIME_FORMAT)}.")
                    file_updated_count += 1
                # download file
                url = file['url']
                response = requests.get(url, headers=headers)
                print(f"Downloading '{filename}'... ", end='')
                with open(os.path.join(DOWNLOAD_DIRECTORY, filename), 'wb') as f:
                    f.write(response.content) 
                successfully_downloaded_before[file['id']] = { 'id': file['id'], 'updated_at': file['updated_at'] }
                file_downloaded_count += 1
                print("Downloaded ✅")

        except Exception as e:
            print(f"Error: Trouble loading a file for {course['course_code']}")
            print("Exception:", e)
            all_successful = False
    if not files_retrieved:
        print(f"No files to retrieve")
    print("")

print(f"{file_locked_count} file(s) locked.")
print(f"{file_updated_count} file(s) updated.")
print(f"{file_downloaded_count} file(s) downloaded.")
print("Note: All files downloaded by this utility will be excluded from future runs.")


with open(DATA, 'w') as f:
    json.dump({
        "courses": courses,
        "successful_retrieves": list(successfully_downloaded_before.values())
    }, f)

