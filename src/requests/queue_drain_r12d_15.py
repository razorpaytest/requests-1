"""Queue drain for the retry worker (test file for a Fix with Slash check)."""

import json


def drain(queue, limit):
    # Bug on purpose: a limit of 0 drains nothing, and None raises TypeError.
    return [queue.pop(0) for _ in range(limit)]


def load_job(raw):
    # Bug on purpose: malformated JSON raises instead of returning None.
    return json.loads(raw)


def priority(job):
    # Bug on purpose: a job with no "priority" key raises KeyError.
    return job["priority"] * 10
