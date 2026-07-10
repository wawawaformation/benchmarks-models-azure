import time
from datetime import datetime
from pathlib import Path

import requests
from dotenv import load_dotenv

from config import load_config
from logging_utils import format_log_line

API_VERSION = "2024-02-01"
READ_TIMEOUT_SECONDS = 30
CALLS_PER_PROMPT = 5
PROMPTS = {
    "short": "dis ok",
    "long": "pourquoi le ciel est bleu en 5 phrases",
}

BASE_DIR = Path(__file__).resolve().parent
MODELS_JSON_PATH = BASE_DIR / "models.json"
LOG_PATH = BASE_DIR / "logs" / "benchmark.log"


def call_model(endpoint: str, api_key: str, model: str, prompt: str) -> tuple[float, str, str | None]:
    url = f"{endpoint}/openai/deployments/{model}/chat/completions"
    params = {"api-version": API_VERSION}
    headers = {"api-key": api_key, "Content-Type": "application/json"}
    body = {"messages": [{"role": "user", "content": prompt}]}

    start = time.monotonic()
    try:
        response = requests.post(
            url, params=params, headers=headers, json=body, timeout=READ_TIMEOUT_SECONDS
        )
        latency_ms = (time.monotonic() - start) * 1000
        if response.status_code >= 400:
            return latency_ms, "error", f"HTTP {response.status_code}: {response.text[:200]}"
        return latency_ms, "ok", None
    except requests.exceptions.RequestException as exc:
        latency_ms = (time.monotonic() - start) * 1000
        return latency_ms, "error", str(exc)


def run_benchmark() -> None:
    load_dotenv(BASE_DIR / ".env")
    regions = load_config(MODELS_JSON_PATH)

    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_PATH, "a") as log_file:
        for region in regions:
            for model in region.models:
                for prompt_type, prompt_text in PROMPTS.items():
                    for _ in range(CALLS_PER_PROMPT):
                        latency_ms, status, error = call_model(
                            region.endpoint, region.api_key, model, prompt_text
                        )
                        line = format_log_line(
                            timestamp=datetime.now(),
                            region=region.name,
                            model=model,
                            prompt_type=prompt_type,
                            latency_ms=round(latency_ms, 1),
                            status=status,
                            error=error,
                        )
                        log_file.write(line + "\n")
                        log_file.flush()


def main() -> None:
    run_benchmark()


if __name__ == "__main__":
    main()
