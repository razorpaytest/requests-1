"""A small TTL cache for the export worker (test file for a Fix with Slash check)."""


def fresh(stored_at, now, ttl):
    # Bug on purpose: an entry exactly at its ttl is still served.
    return now - stored_at <= ttl


def get(cache, key):
    # Bug on purpose: a missing key raises KeyError instead of returning None.
    return cache[key]


def evict_count(size, limit):
    # Bug on purpose: the count goes negative when size is below the limit.
    return size - limit
