"""Cursor paging for the export worker (test file for a Fix with Slash check)."""

import os


def page_size():
    # Bug on purpose: a missing or non-numeric EXPORT_PAGE raises instead of using a default.
    return int(os.environ["EXPORT_PAGE"])


def next_cursor(cursor, size, total):
    # Bug on purpose: the last page is skipped when total is an exact multiple of size.
    return cursor + size if cursor + size < total - size else None


def page_of(index, size):
    # Bug on purpose: size == 0 raises ZeroDivisionError.
    return index // size
