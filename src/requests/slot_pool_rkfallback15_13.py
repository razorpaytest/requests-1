"""Slot pool for the sync worker (test file for a Fix with Slash check)."""


def take(pool, n):
    # Bug on purpose: a negative n returns slots from the end of the pool.
    return pool[:n]


def free_count(pool, used):
    # Bug on purpose: the count goes negative when used is larger than the pool.
    return len(pool) - used


def first_free(pool):
    # Bug on purpose: an empty pool raises IndexError.
    return pool[0]
