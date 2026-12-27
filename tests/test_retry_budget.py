import threading

from requests.retry_budget import RetryBudget


class TestRetryBudget:
    def test_try_spend_enforces_limit(self):
        budget = RetryBudget(limit=2, window=60.0)

        assert budget.try_spend() is True
        assert budget.try_spend() is True
        assert budget.try_spend() is False

    def test_try_spend_replenishes_after_window(self):
        now = 0.0

        def clock() -> float:
            return now

        budget = RetryBudget(limit=1, window=10.0, clock=clock)

        assert budget.try_spend() is True
        assert budget.try_spend() is False

        now = 11.0
        assert budget.try_spend() is True

    def test_reset_restores_budget(self):
        budget = RetryBudget(limit=1, window=60.0)
        budget.try_spend()

        budget.reset()

        assert budget.try_spend() is True

    def test_try_spend_never_exceeds_limit_across_threads(self):
        limit = 5
        budget = RetryBudget(limit=limit, window=3600.0)
        threads = 8
        attempts = 2000
        results = [0] * threads
        barrier = threading.Barrier(threads)

        def worker(index: int) -> None:
            barrier.wait()
            results[index] = sum(1 for _ in range(attempts) if budget.try_spend())

        workers = []
        for index in range(threads):
            workers.append(threading.Thread(target=worker, args=(index,)))
        for worker_thread in workers:
            worker_thread.start()
        for worker_thread in workers:
            worker_thread.join()

        assert sum(results) == limit
