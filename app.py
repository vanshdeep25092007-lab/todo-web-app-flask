"""To-Do: a small Flask web app. People use the pages; programs use the JSON address /api/tasks.

Run it with .venv turned on:

    flask --app app run --debug

then open http://127.0.0.1:5000 in your browser. Ctrl + C in the terminal stops it.

Done for you: the app setup, one database connection per request, the home page and the not-found page.
Your TODOs in this file: 3 (add a task), 5 (mark done and delete) and 7 (the JSON address).
TODOs 1 and 4 are in db.py, TODO 2 is in forms.py and TODO 6 is in templates/index.html.
"""
from __future__ import annotations

import os
import secrets
from datetime import date
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template, request, url_for

import db
from forms import check_task_form


def create_app(settings: dict | None = None) -> Flask:
    """Make the app. check.py passes its own settings, such as a database in a temporary folder, so the
    checks never touch your own list."""
    app = Flask(__name__)
    app.config.update(
        DATABASE=str(Path(app.instance_path) / 'todo.db'),
        # SECRET_KEY signs the short messages shown after an action. On a server, set it as an environment
        # variable; never write it in the code. Here a new random one is made each time the app starts.
        SECRET_KEY=os.environ.get('SECRET_KEY') or secrets.token_hex(32),
    )
    app.config.update(settings or {})

    conn = db.connect(app.config['DATABASE'])      # make the database and its table on the first start
    db.create_tables(conn)
    conn.close()

    def get_db():
        """This request's database connection: opened on first use, closed when the request ends."""
        if 'db' not in g:
            g.db = db.connect(app.config['DATABASE'])
        return g.db

    @app.teardown_appcontext
    def close_db(error=None):
        conn = g.pop('db', None)
        if conn is not None:
            conn.close()

    @app.template_filter('nice_date')
    def nice_date(text: str) -> str:
        """'2026-12-18' shown as 'Fri 18 Dec 2026' (templates/index.html uses it)."""
        day = date.fromisoformat(text)
        return f'{day:%a} {day.day} {day:%b %Y}'

    def show_list(form=None, errors=None, status=200):
        """The home page: the add form (with any messages and what was typed) and every task."""
        tasks = db.all_tasks(get_db())
        open_count = sum(1 for task in tasks if not task['done'])
        page = render_template('index.html', tasks=tasks, form=form or {}, errors=errors or {},
                               open_count=open_count, done_count=len(tasks) - open_count,
                               today=date.today().isoformat())
        return page, status

    @app.get('/')
    def index():
        return show_list()

    @app.post('/tasks')
    def add_task():
        """TODO 3: add a task from the form.
        1. Check it: check_task_form(request.form, the titles of the open tasks, date.today()).
        2. If there are errors, show the list again with the messages and what was typed:
           return show_list(request.form, errors, 400)
        3. Otherwise store it with db.add_task(), call flash(f'Added: {title}') and
           return redirect(url_for('index')), so that refreshing the page does not add it twice."""
        conn = get_db()
        open_titles = [task['title'] for task in db.all_tasks(conn) if not task['done']]
        task, errors = check_task_form(request.form, open_titles, date.today())
        if errors:
            return show_list(request.form, errors, 400)
        db.add_task(conn, task['title'], task['due'])
        flash(f"Added: {task['title']}")
        return redirect(url_for('index'))

    @app.post('/tasks/<int:task_id>/done')
    def mark_done(task_id: int):
        """TODO 5: mark the task done when the form sends done=1, or open again when it sends done=0.
        db.set_done() returns False when there is no such task: then abort(404).
        Otherwise flash 'Marked as done.' or 'Moved back to open.' and redirect to the list."""
        done = request.form.get('done') == '1'
        if not db.set_done(get_db(), task_id, done):
            abort(404)
        flash('Marked as done.' if done else 'Moved back to open.')
        return redirect(url_for('index'))

    @app.post('/tasks/<int:task_id>/delete')
    def delete_task(task_id: int):
        """TODO 5: delete the task, or abort(404) when there is no such task.
        Then flash 'Deleted.' and redirect to the list."""
        if not db.delete_task(get_db(), task_id):
            abort(404)
        flash('Deleted.')
        return redirect(url_for('index'))

    @app.get('/api/tasks')
    def api_tasks():
        """TODO 7: every task as JSON, in the same order as the page, like this:
            {"count": 2, "open": 1, "tasks": [{"id": 1, "title": "...", "due": null, "done": false, ...}]}
        Return a dict: Flask turns it into JSON for you."""
        tasks = db.all_tasks(get_db())
        return {'count': len(tasks), 'open': sum(not task['done'] for task in tasks), 'tasks': tasks}

    @app.errorhandler(404)
    def not_found(error):
        return render_template('not_found.html'), 404

    return app
