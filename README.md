# CanvasFileRetriever: A tool for retrieving files from Canvas
CanvasFileRetriever is a utility that fetches files for your Canvas courses.

## Features
1. Retrieve all files since a given date

2. Avoids redundant downloads
- Files downloaded by the utility will be excluded from future runs
- That said, files which were updated since the last download will be downloaded again

## Usage
### Set up
To set up, 
- Run `python -m venv venv`
- Run `venv\Scripts\activate`
- Run `pip install requirements.txt`
- Generate an access token in Canvas. Instructions can be found [here](https://community.instructure.com/en/instructure/kb/articles/661519-how-do-i-add-a-developer-api-key-for-an-account).
- Run `python script.py --setup`. 
    - The utility prompts for a token lists your Canvas courses, and asks for the comma-separated course codes to sync. 
    It saves the selected courses in `data.json` while retaining download history.

### Fetching files
After setting up, 
if you are running on windows, in cmd, you can run `gcf <number of days>`
otherwise,
run `python script.py <number of days>`.


### Changing course preferences / access token
To change invalid / expired tokens and/or course preferences, run `python script.py --setup`.

To change an existing valid access token, directly modify the `.env` file found in the root folder.



# License
[MIT](https://choosealicense.com/licenses/mit/)