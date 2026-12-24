"""Route refund events to a handler and run a follow-up action.

Nothing in requests calls this yet; it is a self-contained helper.
"""


class RefundHandler:
    def handle(self, event: dict) -> str:
        return "refunded:" + str(event.get("id"))


class AuditAction:
    def run(self, event: dict) -> str:
        return "audited:" + str(event.get("id"))


HANDLERS = {"payment.refunded": RefundHandler()}


def route(event: dict) -> str:
    handler = HANDLERS[event["type"]]
    return handler.handle(event)


def follow_up(action, event: dict) -> str:
    return action.run(event)


def process(event: dict) -> str:
    return route(event)
