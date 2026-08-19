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

access_token = os.getenv("ACCESS_TOKEN")
headers = {"Authorization": f"Bearer {access_token}"}
if len(sys.argv) < 2:
    print("Not enough arguments. Usage: python script.py [No. of days prior]")
    sys.exit()
days_prior = int(sys.argv[1])

# datetime.datetime.now() without arguments functions like datetime.today() which returns the current local date and time, with tzinfo None.
local = datetime.datetime.combine(datetime.datetime.now(), datetime.time.min) - datetime.timedelta(days=days_prior)

# astimezone return a datetime object with new tzinfo attribute tz, adjusting the date and time data so the result is the same UTC time as self, but in tz’s local time.
last_retrieved = local.astimezone(tz=datetime.timezone.utc)

Path(DOWNLOAD_DIRECTORY).mkdir(parents=True, exist_ok=True)
files = []
file_downloaded_count = 0
file_locked_count = 0
with open(DATA, 'r') as f:
    data = json.load(f)
    successfully_downloaded_before = set(data['successful_retrieves'])
    courses = data['courses']
print(f"Retrieving files from {local.strftime('%A, %d %b %Y %I:%M %p')} onwards\n")
all_successful = True
for course in courses:
    print(f"==={course['course_code']}===")
    url = f"https://canvas.nus.edu.sg/api/v1/courses/{course['id']}/files"
    response = requests.get(url, headers=headers)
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

            if (datetime.datetime.fromisoformat(file['created_at']) >= last_retrieved or datetime.datetime.fromisoformat(file['updated_at']) >= last_retrieved):
                files_retrieved = True
                if (file['locked'] or file['hidden'] or file['locked_for_user']):
                    print(f"⚠️ '{filename}' is locked or hidden.")
                    file_locked_count += 1
                    continue
                if file['id'] in successfully_downloaded_before:
                    print(f"⏭️ '{filename}' downloaded before. Skipping...")
                    continue
                # download file
                url = file['url']
                response = requests.get(url, headers=headers)
                print(f"Downloading '{filename}'... ", end='')
                with open(os.path.join(DOWNLOAD_DIRECTORY, filename), 'wb') as f:
                    f.write(response.content) 
                successfully_downloaded_before.add(file['id'])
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
print(f"{file_downloaded_count} file(s) downloaded.")
print("Note: All files downloaded by this utility will be excluded from future runs.")


with open(DATA, 'w') as f:
    json.dump({
        "courses": courses,
        "successful_retrieves": list(successfully_downloaded_before) # problem: hard to remove particular files as you can't associate id with any name.
    }, f)

