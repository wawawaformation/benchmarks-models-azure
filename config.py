import json
import os
from pathlib import Path
from typing import NamedTuple


class RegionConfig(NamedTuple):
    name: str
    resource: str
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
                resource=region_data["resource"],
                api_key=api_key,
                models=region_data["models"],
            )
        )

    return regions
