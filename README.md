# PharmaConnect

PharmaConnect is a full-stack pharmacy benefits member portal built with
Python, Flask, SQLite, HTML, CSS, and JavaScript. It provides a clean,
responsive interface for managing member profiles and reviewing pharmacy
benefit information.

## Features

- Create, view, update, and delete member records
- Search members by name or member ID
- Filter members by pharmacy plan
- View medications, claims, and prior authorizations
- SQLite database with relational tables and cascading deletes
- Form validation and duplicate-member protection
- Responsive, accessible user interface
- JSON API endpoints for member data

## Technology

- Python 3
- Flask
- SQLite
- HTML5 and Jinja templates
- CSS3
- JavaScript
- Gunicorn for production deployment

## API endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/members` | Return all members |
| GET | `/api/members/<member_id>` | Return one member |

## Run locally

1. Clone the repository and enter the project directory.
2. Create and activate a virtual environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Install the dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Start the application:

   ```bash
   python3 app.py
   ```

5. Open `http://127.0.0.1:5000` in a browser.

The database and sample member records are created automatically the first
time the application starts.

## Project structure

```text
backend/
├── app.py
├── database.py
├── data.py
├── requirements.txt
├── render.yaml
├── static/
│   └── style.css
└── templates/
    ├── add_member.html
    ├── edit_member.html
    ├── index.html
    └── member.html
```

## Author

Priya Yelve
