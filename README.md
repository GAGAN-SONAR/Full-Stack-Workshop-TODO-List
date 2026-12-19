<<<<<<< HEAD
# Full-Stack-Workshop-TODO-List
In Day One Of Our Workshop We Done With Full Stack Development Of A Complete To-Do-List App
=======
# Flowlist Productivity Dashboard

A modern productivity application built with Flask, SQLite, Bootstrap 5, Bootstrap Icons, HTML, CSS, and vanilla JavaScript.

## Features

- Task CRUD, completion, reopening, priorities, status, projects, categories, tags, subtasks, and estimated duration.
- Search, filtering, sorting, bulk operations, and confirmed deletion.
- Dynamic dashboard metrics, overdue work, today's tasks, recent completions, and weekly productivity trends.
- Monthly calendar, recurring tasks, theme preferences, CSV/JSON export, and SQLite backup.
- Automatic migration of records from the original `todo` table.

## Requirements

- Python 3.10+
- Flask
- Flask-SQLAlchemy

Install dependencies:

```powershell
pip install -r requirements.txt
```

## Run

```powershell
python app.py
```

Open `http://127.0.0.1:5002`.

Set `DATABASE_URL` to use an alternate SQLite or SQLAlchemy database URI:

```powershell
$env:DATABASE_URL="sqlite:///todo.db"
```

## Tests

```powershell
python -m unittest discover -s tests -v
```

## Structure

```text
app.py                 Application entry point
todoapp/
  __init__.py          Flask factory
  models.py            SQLAlchemy models and legacy migration
  routes.py            Flask Blueprints and application routes
  templates/           Jinja templates
  static/css/app.css   Responsive application styling
  static/js/app.js     Theme, modal, chart, and interaction logic
tests/                 Focused unit tests
instance/todo.db       Default SQLite database
```
>>>>>>> 2f265e5 (initial commit)
