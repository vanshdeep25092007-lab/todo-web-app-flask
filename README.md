# To-Do Web App

A small Flask web app for a to-do list: add tasks with an optional due date, mark them done, delete them, and read them all as JSON. The tasks are kept in SQLite.

**Built for:** Workora Python Development, Task 7 (To-Do Web App with Flask)

![The to-do list in the browser](screenshots/list.png)

## What it does

- Add a task with an optional due date; open tasks come first, the soonest due at the top
- Mark a task done or open again, or delete it, with a short message after each action
- A friendly message under the box for an empty or too-long title, a task already on the list, or a date that is not real or has passed, keeping what was typed
- A JSON address, /api/tasks, that gives every task to other programs
- Every query uses ? placeholders, and every title is shown as plain text
- Changes only by POST, never by opening a link, and a friendly page for an address that does not exist

## Running it on your own computer

1. Install Python 3.10 or newer.
2. Make a virtual environment and turn it on: `python -m venv .venv`, then `.venv\Scripts\activate` on Windows or `source .venv/bin/activate` on macOS and Linux.
3. Install Flask: `pip install -r requirements.txt`.
4. Start the app: `flask --app app run --debug`, then open http://127.0.0.1:5000 in your browser.
5. Run the checks in a second terminal: `python check.py`.

The first start makes the database, `instance/todo.db`. Git leaves it out, so your own tasks stay on your computer.

## Screenshots

ADD YOUR SCREENSHOTS TO A FOLDER CALLED screenshots: THE LIST (list.png, SHOWN AT THE TOP), THE FORM WITH AN ERROR MESSAGE (error.png) AND THE JSON FROM /api/tasks (api.png). SHOW EACH ONE HERE WITH A LINE LIKE THE ONE AT THE TOP AND A SHORT CAPTION.

## Addresses

| Method and address | What it does |
|:--|:--|
| GET / | The list and the add form |
| POST /tasks | Adds a task from the form |
| POST /tasks/ID/done | Marks a task done (done=1) or open again (done=0) |
| POST /tasks/ID/delete | Deletes a task |
| GET /api/tasks | Every task as JSON |

PASTE WHAT http://127.0.0.1:5000/api/tasks SHOWS FOR A FEW PRACTICE TASKS HERE, BETWEEN TWO LINES OF THREE BACKTICKS.

## How I checked it

- `python check.py` runs the checks that came with the task.
- WRITE ONE OR TWO LINES ON WHAT ELSE YOU TESTED BY HAND.

## Live version

IF YOU PUT THE APP ONLINE, ADD THE LINK HERE. IF NOT, DELETE THIS SECTION.

## What this project taught me

WRITE TWO OR THREE SENTENCES IN YOUR OWN WORDS: WHAT WAS NEW, WHAT WAS HARD, WHAT YOU WOULD DO NEXT.
