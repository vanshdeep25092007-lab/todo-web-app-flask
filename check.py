"""check.py: checks your code the way a reviewer would.

    python check.py

Each line says PASS or FAIL, and a FAIL line says what came back instead. It loads your files fresh every
time, so run it after each TODO. Checks that write files work in a temporary copy of the practice data,
so your own files stay as they are. You do not need to change this file.
"""
from __future__ import annotations

import builtins
import contextlib
import getpass
import importlib
import io
import os
import re
import shutil
import sys
import tempfile
import threading
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True          # no __pycache__ folders from the checks
OUT = sys.stdout                         # the terminal: your code's own prints are hidden during a check
LIMIT = 30                               # seconds one check may take
CHECKS: list[tuple[str, object]] = []
results: list[bool] = []


def no_typing(*args, **kwargs):
    raise EOFError('check.py cannot type into input() or getpass(): call them only inside main()')


builtins.input = no_typing
getpass.getpass = no_typing


class Skip(Exception):
    pass


class TooSlow(Exception):
    """A check ran past LIMIT (not Python's TimeoutError, which your own code may raise)."""


def check(name: str):
    """Register a check. Checks run in the order they are written."""
    def register(fn):
        CHECKS.append((name, fn))
        return fn
    return register


def expect(condition, message: str):
    if not condition:
        raise AssertionError(message)


def needs(value, what: str):
    if value is None:
        raise Skip(f'skipped: {what} did not work, so this cannot be tested yet')
    return value


def load(name: str):
    """Import one of your files fresh, so every check sees your latest code."""
    for loaded in [m for m in sys.modules if m == name or m.startswith(name + '.')]:
        del sys.modules[loaded]
    importlib.invalidate_caches()
    return importlib.import_module(name)


def workdir() -> Path:
    """A fresh temporary folder with a copy of data/, for checks that write files."""
    folder = Path(tempfile.mkdtemp(prefix='check-'))
    if (HERE / 'data').is_dir():
        shutil.copytree(HERE / 'data', folder / 'data')
    return folder


def short(value, size: int = 70) -> str:
    text = repr(value)
    return text if len(text) <= size else text[:size - 3] + '...'


def not_installed(err: BaseException) -> bool:
    """True when err is a missing package that requirements.txt lists (so pip install is the fix)."""
    path = HERE / 'requirements.txt'
    if not isinstance(err, ModuleNotFoundError) or not err.name or not path.exists():
        return False
    listed = {re.split(r'[<>=!~;\[\s]', line.strip(), maxsplit=1)[0].lower().replace('-', '_')
              for line in path.read_text(encoding='utf-8').splitlines() if line.strip() and line[0] != '#'}
    return err.name.split('.')[0].lower() in listed


def explain(err: BaseException) -> str:
    if isinstance(err, NotImplementedError):
        return f'not written yet: {err}' if str(err) else 'not written yet'
    if isinstance(err, (AssertionError, Skip, TooSlow)):
        return str(err)
    if not_installed(err):
        return f'{err}: turn on .venv, then run pip install -r requirements.txt'
    if isinstance(err, SyntaxError) and err.filename:
        return f'SyntaxError: {err.msg} ({Path(err.filename).name}, line {err.lineno})'
    frames = [f for f in traceback.extract_tb(err.__traceback__)
              if Path(f.filename).resolve().parent == HERE and Path(f.filename).name != 'check.py']
    where = f' ({Path(frames[-1].filename).name}, line {frames[-1].lineno})' if frames else ''
    return f'{type(err).__name__}: {err}{where}'


def run_one(fn) -> BaseException | None:
    """Run one check with a time limit."""
    outcome: list[BaseException | None] = []

    def target():
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                fn()
            outcome.append(None)
        except BaseException as err:  # noqa: BLE001  (a check reports every kind of error)
            outcome.append(err)

    worker = threading.Thread(target=target, daemon=True)
    worker.start()
    worker.join(LIMIT)
    if worker.is_alive():
        return TooSlow(f'still running after {LIMIT} seconds: look for a loop that never ends')
    return outcome[0]


def say(text: str = ''):
    OUT.write(text + '\n')


# ---------------------------------------------------------------- the checks for this task
# The checks for Task 7: the to-do web app. Every check makes its own database in a temporary folder and
# talks to the app through Flask's test client, which sends requests without a browser or a server. Your own
# list in instance/todo.db is never touched.
import sqlite3
from datetime import date, timedelta
from html.parser import HTMLParser

DAY = date(2026, 12, 8)                  # the "today" the form checks use
SAMPLE = [                               # (title, due, done) for the checks that need tasks already there
    ('Return the library books', '2026-12-15', 0),
    ('Submit the internship task', '2026-12-10', 0),
    ('Call the gas agency', None, 0),
    ('Renew the bus pass', '2026-12-01', 1),
    ('Water the plants', None, 1),
    ('Back up the phone photos', '2026-12-10', 0),
]
ORDER = ['Submit the internship task', 'Back up the phone photos', 'Return the library books',
         'Call the gas agency', 'Renew the bus pass', 'Water the plants']


def fresh_db():
    """db.py with a new, empty database: (module, connection, path)."""
    d = load('db')
    path = workdir() / 'check.db'
    conn = d.connect(str(path))
    d.create_tables(conn)
    return d, conn, path


def seed(path, rows=SAMPLE):
    """Put tasks straight into the table with plain SQL, so a check does not depend on add_task()."""
    conn = sqlite3.connect(str(path))
    conn.executemany('INSERT INTO tasks (title, due, done) VALUES (?, ?, ?)', rows)
    conn.commit()
    conn.close()


def table(path):
    """What another program sees in the table now: (id, title, due, done) rows."""
    conn = sqlite3.connect(str(path))
    rows = conn.execute('SELECT id, title, due, done FROM tasks ORDER BY id').fetchall()
    conn.close()
    return rows


def client(rows=None):
    """A test client for a new app with its own database: (client, database path)."""
    path = workdir() / 'app.db'
    app = load('app').create_app({'TESTING': True, 'DATABASE': str(path), 'SECRET_KEY': 'only-for-checks'})
    if rows:
        seed(path, rows)
    return app.test_client(), path


def went_back(r, what):
    expect(r.status_code in (302, 303), f'{what} should send the browser back to the list with redirect(), '
           f'but the answer was status {r.status_code}')
    where = r.headers.get('Location', '')
    expect(where in ('/', 'http://localhost/'), f'{what} should redirect to the list (/), not to {where!r}')


def page_text(r):
    return r.get_data(as_text=True)


class Forms(HTMLParser):
    """Collects every form on a page: its method, its action, hidden values and button text."""

    def __init__(self):
        super().__init__()
        self.forms, self.button = [], None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == 'form':
            self.forms.append({'method': (a.get('method') or 'get').lower(), 'action': a.get('action'),
                               'hidden': {}, 'buttons': []})
        elif tag == 'input' and a.get('type') == 'hidden' and self.forms:
            self.forms[-1]['hidden'][a.get('name')] = a.get('value')
        elif tag == 'button' and self.forms:
            self.button = ''

    def handle_data(self, data):
        if self.button is not None:
            self.button += data

    def handle_endtag(self, tag):
        if tag == 'button' and self.button is not None:
            self.forms[-1]['buttons'].append(self.button.strip())
            self.button = None


def forms_on(html):
    parser = Forms()
    parser.feed(html)
    return {f['action']: f for f in parser.forms}


@check('The app starts, makes its database and serves its style sheet (done for you)')
def _():
    c, path = client()
    expect(path.exists(), 'create_app() should make the database file')
    r = c.get('/static/style.css')
    expect(r.status_code == 200, f'/static/style.css answered status {r.status_code}')


@check('The tasks table has id, title, due, done and created, and refuses an empty title (done for you)')
def _():
    d, conn, path = fresh_db()
    columns = [row[1] for row in conn.execute('PRAGMA table_info(tasks)')]
    expect(columns == ['id', 'title', 'due', 'done', 'created'], f'the columns are {columns}')
    try:
        conn.execute("INSERT INTO tasks (title) VALUES ('   ')")
    except sqlite3.IntegrityError:
        return
    raise AssertionError('the table should refuse a title of only spaces (see the CHECK in schema.sql)')


@check('A page that does not exist shows the friendly not-found page (done for you)')
def _():
    c, _ = client()
    r = c.get('/no-such-page')
    expect(r.status_code == 404 and 'Back to your list' in page_text(r),
           f'expected status 404 and the page from templates/not_found.html, got status {r.status_code}')


@check('No secret key is written in the code (keep it that way)')
def _():
    pattern = re.compile(r'(?i)secret_key\W{0,3}\s*[=:]\s*[\'"][^\'"]{6,}[\'"]')
    for path in sorted(HERE.glob('*.py')):
        if path.name == 'check.py':
            continue
        hit = pattern.search(path.read_text(encoding='utf-8'))
        if hit:
            raise AssertionError(f'{path.name} seems to contain a secret key: {hit.group(0)[:24]}... Read it '
                                 'from the SECRET_KEY environment variable instead')


@check('TODO 1: add_task() stores the task exactly as typed, commits it and returns its new id')
def _():
    d, conn, path = fresh_db()
    first = d.add_task(conn, 'Pay the electricity bill', '2026-12-20')
    second = d.add_task(conn, "Buy Mum's birthday card", None)
    expect((first, second) == (1, 2), f'expected the ids 1 and 2, got {short(first)} and {short(second)}')
    rows = table(path)
    expect(rows == [(1, 'Pay the electricity bill', '2026-12-20', 0), (2, "Buy Mum's birthday card", None, 0)],
           'another connection sees ' + short(rows, 160) + ': did you call conn.commit()?')


@check('TODO 1: all_tasks() lists open tasks first, then by due date, with no date last')
def _():
    d, conn, path = fresh_db()
    seed(path)
    tasks = d.all_tasks(conn)
    expect(isinstance(tasks, list) and all(isinstance(t, dict) for t in tasks),
           f'all_tasks() should return a list of dicts (as_dict does that), got {short(tasks)}')
    titles = [t['title'] for t in tasks]
    expect(titles == ORDER, f'expected the order {ORDER}, got {titles}')
    expect(tasks[0] == {'id': 2, 'title': 'Submit the internship task', 'due': '2026-12-10', 'done': False,
                        'created': tasks[0].get('created')} and tasks[4]['done'] is True,
           f'each task should be a dict like as_dict() makes, got {short(tasks[0], 150)}')


@check('TODO 2: the title is tidied; empty, too long or already on the list gives a message')
def _():
    f = load('forms')
    task, errors = f.check_task_form({'title': '   Read   chapter 4 ', 'due': ''}, [], DAY)
    expect(errors == {} and task == {'title': 'Read chapter 4', 'due': None},
           f'for "   Read   chapter 4 " expected task {{"title": "Read chapter 4", "due": None}} and no errors, '
           f'got {short(task)} and {short(errors)}')
    cases = [({'title': '    '}, [], f.MESSAGES['no_title']),
             ({'title': 'x' * (f.TITLE_MAX + 1)}, [], f.MESSAGES['too_long'].format(max=f.TITLE_MAX,
                                                                                   length=f.TITLE_MAX + 1)),
             ({'title': 'read  CHAPTER 4'}, ['Read chapter 4'], f.MESSAGES['duplicate'])]
    for form, open_titles, message in cases:
        _, errors = f.check_task_form(form, open_titles, DAY)
        expect(errors.get('title') == message, f'for the title {short(form["title"], 30)} expected the message '
               f'{message!r}, got {short(errors)}')
    _, errors = f.check_task_form({'title': 'y' * f.TITLE_MAX}, [], DAY)
    expect(errors == {}, f'a title of exactly TITLE_MAX characters is allowed, got {short(errors)}')
    _, errors = f.check_task_form({'title': 'Read chapter 4'}, [], DAY)
    expect(errors == {}, 'a title that matches a DONE task is fine: only open tasks count as already on the list')


@check('TODO 2: a due date must be a real date, today or later; an empty date is fine')
def _():
    f = load('forms')
    for typed, want in [('2026-12-31', '2026-12-31'), (' 2026-12-08 ', '2026-12-08'), ('', None)]:
        task, errors = f.check_task_form({'title': 'Pack for the trip', 'due': typed}, [], DAY)
        expect(errors == {} and task.get('due') == want, f'the date {typed!r} should be accepted as {want!r}, '
               f'got {short(task)} and {short(errors)}')
    for typed, key in [('2026-02-30', 'bad_date'), ('next Friday', 'bad_date'), ('31-12-2026', 'bad_date'),
                       ('2026-12-07', 'past_date')]:
        _, errors = f.check_task_form({'title': 'Pack for the trip', 'due': typed}, [], DAY)
        expect(errors.get('due') == f.MESSAGES[key], f'the date {typed!r} should give the {key} message, '
               f'got {short(errors)}')
    _, errors = f.check_task_form({'title': '', 'due': 'soon'}, [], DAY)
    expect(set(errors) == {'title', 'due'}, f'two mistakes should give two messages, got {short(errors)}')


@check('TODO 3: adding a task stores it, says so and sends the browser back to the list')
def _():
    c, path = client()
    due = (date.today() + timedelta(days=3)).isoformat()
    r = c.post('/tasks', data={'title': 'Finish the README', 'due': due})
    went_back(r, 'adding a task')
    expect(table(path) == [(1, 'Finish the README', due, 0)], f'the table holds {short(table(path), 120)}')
    html = page_text(c.get('/'))
    expect('Finish the README' in html, 'the new task should be on the list')
    expect('Added: Finish the README' in html, 'the list should show the message "Added: Finish the README" '
           '(flash it before the redirect)')
    c.post('/tasks', data={'title': 'Learn the <table> tag', 'due': ''})
    html = page_text(c.get('/'))
    expect('Learn the &lt;table&gt; tag' in html, 'a title with a tag in it should be shown as text: use '
           'render_template, which escapes it, and never mark it safe')


@check('TODO 3: a form with mistakes shows the messages, keeps what was typed and stores nothing')
def _():
    c, path = client()
    m = load('forms').MESSAGES
    r = c.post('/tasks', data={'title': '   ', 'due': '2026-02-30'})
    expect(r.status_code == 400, f'a form with mistakes should get status 400, got {r.status_code}')
    html = page_text(r)
    for message in (m['no_title'], m['bad_date']):
        expect(message in html, f'the page should show {message!r}')
    expect('value="2026-02-30"' in html, 'the page should keep what was typed: show_list(request.form, ...)')
    expect(table(path) == [], f'nothing should be stored, but the table holds {short(table(path))}')
    c.post('/tasks', data={'title': 'Fix the bicycle', 'due': ''})
    r = c.post('/tasks', data={'title': 'fix the BICYCLE', 'due': ''})
    expect(r.status_code == 400 and m['duplicate'] in page_text(r) and len(table(path)) == 1,
           'adding the same open task twice should show the "already on your list" message and store it once')


@check('TODO 4: set_done() and delete_task() change one task, commit, and say if it was there')
def _():
    d, conn, path = fresh_db()
    seed(path, SAMPLE[:3])
    expect(d.set_done(conn, 2, True) is True, 'set_done(conn, 2, True) should return True')
    expect([row[3] for row in table(path)] == [0, 1, 0], f'only task 2 should be done: {short(table(path), 150)}')
    expect(d.set_done(conn, 2, False) is True and table(path)[1][3] == 0, 'set_done(conn, 2, False) should open it '
           'again and return True')
    expect(d.set_done(conn, 99, True) is False, 'set_done() for a task that is not there should return False')
    expect(d.delete_task(conn, 1) is True, 'delete_task(conn, 1) should return True')
    expect([row[0] for row in table(path)] == [2, 3], f'only task 1 should be gone: {short(table(path), 150)}')
    expect(d.delete_task(conn, 1) is False, 'deleting the same task again should return False')


@check('TODO 5: the done and delete addresses change the task and go back to the list')
def _():
    c, path = client(SAMPLE[:3])
    went_back(c.post('/tasks/2/done', data={'done': '1'}), 'marking a task done')
    expect(table(path)[1][3] == 1, 'POST /tasks/2/done with done=1 should mark task 2 done')
    went_back(c.post('/tasks/2/done', data={'done': '0'}), 'moving a task back to open')
    expect(table(path)[1][3] == 0, 'POST /tasks/2/done with done=0 should open task 2 again')
    went_back(c.post('/tasks/3/delete'), 'deleting a task')
    expect([row[0] for row in table(path)] == [1, 2], 'POST /tasks/3/delete should delete task 3')
    expect('Deleted.' in page_text(c.get('/')), 'the list should show the message "Deleted."')


@check('TODO 5: an unknown task gives the not-found page, and a plain visit cannot delete')
def _():
    c, path = client(SAMPLE[:2])
    for address in ('/tasks/99/done', '/tasks/99/delete'):
        r = c.post(address, data={'done': '1'})
        expect(r.status_code == 404, f'POST {address} should answer 404 (abort(404)), got {r.status_code}')
    r = c.get('/tasks/1/delete')
    expect(r.status_code == 405, f'opening /tasks/1/delete as a link should not delete: expected status 405, '
           f'got {r.status_code}. Keep @app.post on the route')
    expect(len(table(path)) == 2, 'no task should be gone')


@check('TODO 6: each task shows its due date, a Done or Undo button and a Delete button')
def _():
    c, _ = client([('Submit the internship task', '2099-12-10', 0), ('Renew the bus pass', None, 1)])
    html = page_text(c.get('/'))
    forms = forms_on(html)
    one, two = forms.get('/tasks/1/done'), forms.get('/tasks/2/done')
    expect(one and one['method'] == 'post' and one['hidden'].get('done') == '1' and one['buttons'] == ['Done'],
           'an open task needs <form method="post" action="/tasks/1/done"> with a hidden done=1 and a Done '
           f'button: found {short(one)}')
    expect(two and two['method'] == 'post' and two['hidden'].get('done') == '0' and two['buttons'] == ['Undo'],
           f'a done task needs the same form with done=0 and an Undo button: found {short(two)}')
    for n in (1, 2):
        form = forms.get(f'/tasks/{n}/delete')
        expect(form and form['method'] == 'post' and form['buttons'] == ['Delete'],
               f'task {n} needs <form method="post" action="/tasks/{n}/delete"> with a Delete button')
    expect('Thu 10 Dec 2099' in html, 'the due date should be shown with the nice_date filter: Thu 10 Dec 2099')


@check('TODO 7: /api/tasks answers with JSON: a count, the open count and every task')
def _():
    c, _ = client()
    r = c.get('/api/tasks')
    expect(r.status_code == 200 and r.is_json, f'expected status 200 with JSON, got {r.status_code} '
           f'{r.mimetype}')
    expect(r.get_json() == {'count': 0, 'open': 0, 'tasks': []}, f'with no tasks expected '
           f'{{"count": 0, "open": 0, "tasks": []}}, got {short(r.get_json())}')
    c, _ = client(SAMPLE)
    data = c.get('/api/tasks').get_json()
    expect(data.get('count') == 6 and data.get('open') == 4, f'expected count 6 and open 4, got {short(data)}')


@check('TODO 7: the JSON tasks are in the page order, with true or false for done and null for no date')
def _():
    c, _ = client(SAMPLE)
    tasks = c.get('/api/tasks').get_json()['tasks']
    expect([t.get('title') for t in tasks] == ORDER, f'expected the same order as the page: {ORDER}')
    third, last = tasks[3], tasks[5]
    expect(set(third) == {'id', 'title', 'due', 'done', 'created'}, f'each task needs id, title, due, done and '
           f'created, got {sorted(third)}')
    expect(third['due'] is None and third['done'] is False and last['done'] is True,
           f'expected "due": null and "done": false or true, got {short(third)}')

# ---------------------------------------------------------------- run them
if __name__ == '__main__':
    say('Checking your code\n')
    for name, fn in CHECKS:
        err = run_one(fn)
        results.append(err is None)
        say(f'  {"PASS" if err is None else "FAIL"}  {name}')
        if err is not None:
            say(f'        {explain(err)}')
    passed = sum(results)
    say(f'\n{passed} of {len(results)} checks passed.')
    if passed == len(results):
        say('Your code does everything the checker tests. Now work through the test plan in the guide.')
    OUT.flush()
    os._exit(0 if passed == len(results) else 1)
