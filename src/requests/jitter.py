"""Random jitter for retry delays."""
import random


def jittered(delay, ratio=0.1, rng=random.random):
    spread = delay * ratio
    return delay - spread + 2 * spread * rng()
