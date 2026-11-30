from contextvars import ContextVar

correlation_id = ContextVar('request_correlation_id', default=None)

