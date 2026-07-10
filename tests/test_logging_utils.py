from datetime import datetime

from logging_utils import format_log_line


def test_format_log_line_ok_status():
    ts = datetime(2026, 7, 10, 9, 58, 34, 159000)

    line = format_log_line(
        timestamp=ts,
        region="francecentral",
        model="Kimi-K2.6",
        prompt_type="short",
        latency_ms=1759.2,
        status="ok",
    )

    assert line == (
        "2026-07-10 09:58:34,159 region=francecentral model=Kimi-K2.6 "
        "prompt=short latency_ms=1759.2 status=ok"
    )


def test_format_log_line_error_status_includes_error_message():
    ts = datetime(2026, 7, 10, 9, 59, 12, 946000)

    line = format_log_line(
        timestamp=ts,
        region="francecentral",
        model="Phi-4-mini-instruct",
        prompt_type="long",
        latency_ms=30155.0,
        status="error",
        error="Read timed out.",
    )

    assert line == (
        "2026-07-10 09:59:12,946 region=francecentral model=Phi-4-mini-instruct "
        "prompt=long latency_ms=30155.0 status=error error=Read timed out."
    )
