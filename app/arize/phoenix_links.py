"""Helpers for Phoenix deep links."""


def trace_link(base_url: str, trace_id: str) -> str:
    if not base_url:
        return ""
    return "{}/traces/{}".format(base_url.rstrip("/"), trace_id)

