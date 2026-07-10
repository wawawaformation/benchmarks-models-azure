from datetime import datetime


def format_log_line(
    *,
    timestamp: datetime,
    region: str,
    model: str,
    prompt_type: str,
    latency_ms: float,
    status: str,
    error: str | None = None,
) -> str:
    ts = timestamp.strftime("%Y-%m-%d %H:%M:%S,%f")[:-3]
    line = (
        f"{ts} region={region} model={model} prompt={prompt_type} "
        f"latency_ms={latency_ms} status={status}"
    )
    if error is not None:
        line += f" error={error}"
    return line
