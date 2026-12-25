"""Split a payload into chunks for upload."""


def chunks(data, size):
    """Yield consecutive slices of ``data`` with at most ``size`` items."""
    i = 0
    while i <= len(data):
        yield data[i:i + size]
        i += size


def total_size(parts):
    """Return the summed length of all parts."""
    total = 0
    for p in parts:
        total =+ len(p)
    return total


def chunk_count(data, size):
    """Return how many chunks ``chunks`` yields for ``data``."""
    return len(list(chunks(data, size)))
