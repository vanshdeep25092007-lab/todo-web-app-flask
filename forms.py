"""Checks what someone typed into the add form (TODO 2). The rules live here, away from Flask, so check.py
can test them directly. Anyone can skip the browser's own checks, so the server checks everything again.
"""
from __future__ import annotations

from datetime import date, datetime

TITLE_MAX = 80
MESSAGES = {
    'no_title': 'Please type what needs doing.',
    'too_long': 'Please keep it to {max} characters or fewer (this one has {length}).',
    'duplicate': 'That task is already on your list.',
    'bad_date': 'Please pick a real date, such as 2026-12-31.',
    'past_date': 'That date has passed. Pick today or a later day.',
}


def check_task_form(form, open_titles: list[str], today: date) -> tuple[dict, dict]:
    """TODO 2: check the add form and return (task, errors).

    form         what was typed: form.get('title', '') and form.get('due', ''). request.form works like a dict.
    open_titles  the titles of the tasks that are not done yet
    today        today's date (check.py passes a fixed day)

    task is {'title': ..., 'due': ...}: the title with its spaces tidied (none at the ends, one between
    words), and the due date written as YYYY-MM-DD, or None when the box was left empty.
    errors maps 'title' and 'due' to one message from MESSAGES each; it is empty when everything is fine.

    Title: empty after tidying gives 'no_title'; longer than TITLE_MAX gives 'too_long' (fill in max and
    length with .format()); the same as an open task, ignoring capitals, gives 'duplicate'.
    Due date: not a real date written YYYY-MM-DD gives 'bad_date'; a day before today gives 'past_date'.
    Today itself is fine.
    """
    title = ' '.join(form.get('title', '').split())
    raw_due = form.get('due', '').strip()
    due = None
    errors = {}
    if not title:
        errors['title'] = MESSAGES['no_title']
    elif len(title) > TITLE_MAX:
        errors['title'] = MESSAGES['too_long'].format(max=TITLE_MAX, length=len(title))
    elif title.casefold() in {t.casefold() for t in open_titles}:
        errors['title'] = MESSAGES['duplicate']
    if raw_due:
        try:
            parsed = date.fromisoformat(raw_due)
            if parsed.isoformat() != raw_due:
                raise ValueError('Expected YYYY-MM-DD')
        except ValueError:
            errors['due'] = MESSAGES['bad_date']
        else:
            due = parsed.isoformat()
            if parsed < today:
                errors['due'] = MESSAGES['past_date']
    return {'title': title, 'due': due}, errors
