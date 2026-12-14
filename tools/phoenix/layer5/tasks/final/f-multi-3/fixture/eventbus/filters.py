"""Helpers that wrap handlers."""


def only_if(predicate, handler):
    """Return a handler that calls `handler` only when predicate(payload) is true."""
    def wrapper(payload):
        if predicate(payload):
            handler(payload)
    return wrapper
