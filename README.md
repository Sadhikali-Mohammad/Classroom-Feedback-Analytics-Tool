# Classroom Feedback Analytics Tool

A Flask and MongoDB web app where students rate and comment on classes, and admins create feedback sessions and view score charts.

## Features
- Student signup and login with hashed passwords
- Students give a rating (1 to 5) and a comment, once per session
- Admin creates feedback sessions with a deadline
- Admin views score charts and comments

## Tech Stack
Python, Flask, MongoDB Atlas, HTML

## How to Run
1. Download or clone this repository.
2. Install the packages: `pip install -r requirements.txt`
3. Create a `.env` file next to `app.py`:

```
SECRET_KEY=any-long-random-text
MONGO_URI=your-mongodb-connection-string
ADMIN_USERNAME=choose-a-username
ADMIN_PASSWORD=choose-a-password
```

4. Run `python app.py`
5. Open http://127.0.0.1:5000
