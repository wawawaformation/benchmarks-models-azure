# Benchmark Azure AI Stability - Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a cron-driven Python script that probes every Azure OpenAI deployment across 2 regions (5 short-prompt + 5 long-prompt calls each) and appends latency/status results to a log file, to diagnose intermittent timeouts over a 4-day window.

**Architecture:** Single `uv` project with one script (`benchmark.py`) that reads `models.json` (endpoints + model list, no secrets) and `.env` (API keys per region), makes raw `requests` POST calls to the Azure OpenAI chat completions API (no SDK, 30s read timeout), and appends one text log line per call to `logs/benchmark.log`. The script is one-shot; cron re-invokes it every 15 minutes for 4 days. No retries — every failure is diagnostic signal.

**Tech Stack:** Python 3.12+, `uv` (project + dependency management), `requests`, `python-dotenv`, `pytest` for the two targeted tests.

## Global Constraints

- Read timeout on every HTTP call: 30 seconds (from spec).
- Chat completions API: `POST {endpoint}/openai/deployments/{model}/chat/completions?api-version=2024-02-01`, header `api-key: {key}`, body `{"messages": [{"role": "user", "content": "..."}]}` (confirmed by user).
- Per model per run: 5 calls with prompt `"dis ok"` (prompt=short) + 5 calls with prompt `"pourquoi le ciel est bleu en 5 phrases"` (prompt=long).
- `models.json` stores the full `https://{resource}.openai.azure.com` base URL per region (no `services.ai.azure.com` transformation logic) and must NOT contain API keys.
- API keys live in `.env` as `AZURE_KEY_SWEEDEN` and `AZURE_KEY_FRANCECENTRAL`.
- Log line format: `{timestamp} region={region} model={model} prompt={short|long} latency_ms={float} status={ok|error} [error={message}]`
- No SDK dependency (`azure-ai-inference`, `openai`) — raw `requests` only.
- No automatic retries on failure.
- `.gitignore` excludes `.env` (secrets) — Docker-compatible for future server deployment.

---

### Task 1: Project scaffolding with uv, and secret-free `models.json`

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `.env.example`
- Modify: `models.json`
- Create: `logs/.gitkeep`

**Interfaces:**
- Produces: `models.json` schema consumed by Task 2 — `{"<region>": {"endpoint": "https://<resource>.openai.azure.com", "models": ["<model>", ...]}}`.
- Produces: `.env` variable names consumed by Task 2 — `AZURE_KEY_SWEEDEN`, `AZURE_KEY_FRANCECENTRAL`.

- [ ] **Step 1: Initialize the uv project**

Run: `cd /media/david/projets/formation_dev_ia_agentique/lab/benchmark-azure && uv init --name benchmark-azure --python 3.12 --no-workspace`

Expected: creates `pyproject.toml`, `main.py` (delete `main.py`, we don't use it), `.python-version`, `README.md`.

```bash
rm -f main.py
```

- [ ] **Step 2: Add runtime and dev dependencies**

Run:
```bash
uv add requests python-dotenv
uv add --dev pytest
```

Expected: `pyproject.toml` gets a `dependencies` list with `requests` and `python-dotenv`, and a `[dependency-groups] dev = ["pytest"]` section. `uv.lock` is created/updated.

- [ ] **Step 3: Rewrite `models.json` without secrets, using full openai.azure.com URLs**

```json
{
    "sweeden": {
        "endpoint": "https://dlegrandext-4532-resource.openai.azure.com",
        "models": [
            "claude-opus-4-7",
            "DeepSeek-V4-Pro"
        ]
    },
    "francecentral": {
        "endpoint": "https://dlegrandext-6309-resource.openai.azure.com",
        "models": [
            "gpt-5.4-nano",
            "gpt-5.4-mini",
            "gpt-5.4",
            "DeepSeek-V3.2",
            "Phi-4-mini-instruct",
            "Kimi-K2.6"
        ]
    }
}
```

- [ ] **Step 4: Create `.env.example` as the committed template**

```
AZURE_KEY_SWEEDEN=
AZURE_KEY_FRANCECENTRAL=
```

- [ ] **Step 5: Create `.gitignore`**

```
.env
logs/*.log
__pycache__/
*.pyc
.venv/
```

- [ ] **Step 6: Create `logs/.gitkeep` so the directory is versioned but log files are not**

```bash
mkdir -p logs && touch logs/.gitkeep
```

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml uv.lock .gitignore .env.example models.json logs/.gitkeep .python-version README.md
git commit -m "chore: scaffold uv project and secret-free models.json"
```

---

### Task 2: Config loading (`config.py`) with tests

**Files:**
- Create: `config.py`
- Create: `tests/test_config.py`

**Interfaces:**
- Consumes: `models.json` schema and `.env` variable names from Task 1.
- Produces: `load_config() -> list[RegionConfig]` where `RegionConfig` is a `NamedTuple(name: str, endpoint: str, api_key: str, models: list[str])`. Consumed by Task 3 (`benchmark.py`) and Task 4 (`log_line`, indirectly via region name only).

- [ ] **Step 1: Write the failing test for config loading**

Create `tests/test_config.py`:

```python
import json
import os

import pytest

from config import RegionConfig, load_config


@pytest.fixture
def models_json(tmp_path, monkeypatch):
    data = {
        "sweeden": {
            "endpoint": "https://example-sweeden.openai.azure.com",
            "models": ["model-a", "model-b"],
        },
        "francecentral": {
            "endpoint": "https://example-france.openai.azure.com",
            "models": ["model-c"],
        },
    }
    path = tmp_path / "models.json"
    path.write_text(json.dumps(data))
    monkeypatch.setenv("AZURE_KEY_SWEEDEN", "key-sweeden")
    monkeypatch.setenv("AZURE_KEY_FRANCECENTRAL", "key-france")
    return path


def test_load_config_parses_all_regions_and_models(models_json):
    regions = load_config(models_json)

    assert len(regions) == 2
    by_name = {r.name: r for r in regions}
    assert by_name["sweeden"] == RegionConfig(
        name="sweeden",
        endpoint="https://example-sweeden.openai.azure.com",
        api_key="key-sweeden",
        models=["model-a", "model-b"],
    )
    assert by_name["francecentral"] == RegionConfig(
        name="francecentral",
        endpoint="https://example-france.openai.azure.com",
        api_key="key-france",
        models=["model-c"],
    )


def test_load_config_raises_on_missing_env_key(models_json, monkeypatch):
    monkeypatch.delenv("AZURE_KEY_SWEEDEN", raising=False)

    with pytest.raises(RuntimeError, match="AZURE_KEY_SWEEDEN"):
        load_config(models_json)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'config'`

- [ ] **Step 3: Write `config.py`**

```python
import json
import os
from pathlib import Path
from typing import NamedTuple


class RegionConfig(NamedTuple):
    name: str
    endpoint: str
    api_key: str
    models: list[str]


def _env_var_name(region_name: str) -> str:
    return f"AZURE_KEY_{region_name.upper()}"


def load_config(models_path: Path) -> list[RegionConfig]:
    data = json.loads(Path(models_path).read_text())

    regions = []
    for region_name, region_data in data.items():
        env_var = _env_var_name(region_name)
        api_key = os.environ.get(env_var)
        if not api_key:
            raise RuntimeError(f"Missing environment variable: {env_var}")

        regions.append(
            RegionConfig(
                name=region_name,
                endpoint=region_data["endpoint"],
                api_key=api_key,
                models=region_data["models"],
            )
        )

    return regions
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_config.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add config.py tests/test_config.py
git commit -m "feat: add config loading for regions, models and API keys"
```

---

### Task 3: Log line formatting (`logging_utils.py`) with tests

**Files:**
- Create: `logging_utils.py`
- Create: `tests/test_logging_utils.py`

**Interfaces:**
- Consumes: nothing from earlier tasks (pure formatting module).
- Produces: `format_log_line(*, timestamp: datetime, region: str, model: str, prompt_type: str, latency_ms: float, status: str, error: str | None = None) -> str`. Consumed by Task 4 (`benchmark.py`).

- [ ] **Step 1: Write the failing test for log formatting**

Create `tests/test_logging_utils.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/test_logging_utils.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'logging_utils'`

- [ ] **Step 3: Write `logging_utils.py`**

```python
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_logging_utils.py -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add logging_utils.py tests/test_logging_utils.py
git commit -m "feat: add log line formatting"
```

---

### Task 4: Benchmark runner (`benchmark.py`)

**Files:**
- Create: `benchmark.py`

**Interfaces:**
- Consumes: `load_config(models_path: Path) -> list[RegionConfig]` from Task 2 (`config.py`); `format_log_line(...)` from Task 3 (`logging_utils.py`).
- Produces: `call_model(endpoint: str, api_key: str, model: str, prompt: str) -> tuple[float, str, str | None]` returning `(latency_ms, status, error)`. Produces the `main()` entry point run by cron.

This task has no isolated unit test (it performs real network I/O against Azure). Verification is manual, per Step 4 below, matching the spec's stated test strategy (no HTTP mocking).

- [ ] **Step 1: Write `benchmark.py`**

```python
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
```

- [ ] **Step 2: Populate real secrets locally (not committed)**

```bash
cp .env.example .env
```

Edit `.env` and fill in the real values for `AZURE_KEY_SWEEDEN` and `AZURE_KEY_FRANCECENTRAL` (copy from the previous `models.json` `key` fields before they were removed, or from wherever the keys are stored).

- [ ] **Step 3: Run the full test suite to confirm no regressions**

Run: `uv run pytest -v`
Expected: PASS (4 tests: 2 from `test_config.py`, 2 from `test_logging_utils.py`)

- [ ] **Step 4: Manual verification run against real Azure endpoints**

Run: `uv run python benchmark.py`

Expected: the command completes (may take a while — up to 8 models × 2 prompts × 5 calls, each up to 30s on timeout). Inspect the output:

```bash
tail -20 logs/benchmark.log
```

Expected: lines matching the format from Task 3's tests, covering both regions and all configured models, each with `status=ok` or `status=error error=...`.

- [ ] **Step 5: Commit**

```bash
git add benchmark.py
git commit -m "feat: add benchmark runner calling Azure chat completions"
```

Note: `.env` is not committed (excluded by `.gitignore` from Task 1).

---

### Task 5: README with cron setup instructions

**Files:**
- Modify: `README.md`

**Interfaces:**
- Consumes: nothing (documentation only).

- [ ] **Step 1: Write `README.md`**

```markdown
# benchmark-azure

Script de collecte de logs de latence/disponibilité sur les déploiements Azure OpenAI (régions `sweeden` et `francecentral`), pour diagnostiquer une instabilité (timeouts, latence variable) observée dans le temps.

## Setup

```bash
uv sync
cp .env.example .env
# éditer .env et renseigner AZURE_KEY_SWEEDEN et AZURE_KEY_FRANCECENTRAL
```

## Exécution manuelle

```bash
uv run python benchmark.py
```

Chaque exécution effectue, pour chaque modèle des 2 régions listées dans `models.json` : 5 appels avec un prompt court ("dis ok") et 5 appels avec un prompt long ("pourquoi le ciel est bleu en 5 phrases"). Les résultats sont ajoutés à `logs/benchmark.log`.

## Installation en cron (toutes les 15 minutes)

```bash
crontab -e
```

Ajouter la ligne (remplacer `/path/to/benchmark-azure` par le chemin réel) :

```
*/15 * * * * cd /path/to/benchmark-azure && uv run python benchmark.py >> logs/cron.log 2>&1
```

## Format des logs

```
2026-07-10 09:58:34,159 region=francecentral model=Kimi-K2.6 prompt=short latency_ms=1759.2 status=ok
2026-07-10 09:59:12,946 region=francecentral model=Phi-4-mini-instruct prompt=long latency_ms=30155.0 status=error error=Read timed out.
```

## Tests

```bash
uv run pytest -v
```
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: add setup and cron installation instructions"
```

---

## Self-Review Notes

- **Spec coverage:** all sections of the design doc are covered — project scaffolding + secret-free `models.json` (Task 1), config loading (Task 2), log format (Task 3), benchmark runner with error handling for timeout/connection/HTTP errors (Task 4), cron documentation (Task 5). Targeted tests for config parsing and log formatting match the spec's stated test strategy; no HTTP mocking, consistent with "sans mock des appels HTTP réels."
- **Placeholder scan:** no TBD/TODO; the one manual step (filling real API keys into `.env`) is inherently a human action, not a deferred implementation detail — code and commands are complete everywhere else.
- **Type consistency:** `RegionConfig` fields (`name`, `endpoint`, `api_key`, `models`) are identical between Task 2's definition and Task 4's usage (`region.endpoint`, `region.api_key`, `region.name`, `region.models`). `format_log_line` keyword arguments in Task 3 match the call site in Task 4 exactly (`timestamp`, `region`, `model`, `prompt_type`, `latency_ms`, `status`, `error`).
