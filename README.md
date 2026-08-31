# CanvasFileRetriever: A tool for retrieving files from Canvas
CanvasFileRetriever is a utility that fetches files for your courses.

## Features
1. Retrieve all files since a given date

2. Avoids redundant downloads
- Files downloaded by the utility will be excluded from future runs
- That said, files which were updated since the last download will be downloaded again


## Set up
To set up, 
- `python -m venv venv`
- `venv\Scripts\activate`
- `pip install requirements.txt`
- generate an access token in Canvas, create a `.env` file and enter `ACCESS_TOKEN=<your access token>` in the file
- create a file `data.json` and fill in the ids and course_codes for each of your courses:
```json
{
    "courses": [
        {
            "id": 93794,
            "course_code": "CS3103"
        },
        {
            "id": 96996,
            "course_code": "CS3223"
        },
        ...
    ],
    "successful_retrieves": []
}
```
- Note: the id can be found from the url when you navigate to your course page on canvas on the web.
    - e.g for `https://canvas.nus.edu.sg/courses/96996`, course id is `96996`.


## Usage
To run, 
if you are running on windows, in cmd, you can run `gcf <number of days>`
otherwise,
run `python script.py <number of days>`


# License
[MIT](https://choosealicense.com/licenses/mit/)