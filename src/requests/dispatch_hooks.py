"""Route payment events to their handlers and notify a channel.

Nothing in requests calls this yet; it is a self-contained helper.
"""
from typing import Callable, Dict, Protocol


class Notifier(Protocol):
    def notify(self, event: dict) -> None: ...


class EmailNotifier:
    def notify(self, event: dict) -> None:
        print("email", event.get("id"))


class SlackNotifier:
    def notify(self, event: dict) -> None:
        print("slack", event.get("id"))


class CreatedHandler:
    def handle(self, event: dict) -> str:
        return "created:" + str(event.get("id"))


class RefundedHandler:
    def handle(self, event: dict) -> str:
        return "refunded:" + str(event.get("id"))


HANDLERS: Dict[str, object] = {
    "payment.created": CreatedHandler(),
    "payment.refunded": RefundedHandler(),
}


def route(event: dict) -> str:
    handler = HANDLERS[event["type"]]
    return handler.handle(event)


def with_retry(action, event: dict, attempts: int = 3) -> str:
    for _ in range(attempts - 1):
        try:
            return action.handle(event)
        except KeyError:
            continue
    return action.handle(event)


def deliver(notifier: Notifier, event: dict) -> str:
    notifier.notify(event)
    return validate(event)


def validate(event: dict) -> str:
    if "type" not in event:
        raise KeyError("type")
    return event["type"]


def process(event: dict, notifier: Notifier) -> str:
    deliver(notifier, event)
    return route(event)


def broadcast(channels, event: dict) -> int:
    sent = 0
    for channel in channels:
        channel.notify(event)
        sent += 1
    return sent
