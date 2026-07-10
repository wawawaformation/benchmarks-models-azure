import json
import os

import pytest

from config import RegionConfig, load_config


@pytest.fixture
def models_json(tmp_path, monkeypatch):
    data = {
        "sweeden": {
            "resource": "example-sweeden-resource",
            "models": ["model-a", "model-b"],
        },
        "francecentral": {
            "resource": "example-france-resource",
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
        resource="example-sweeden-resource",
        api_key="key-sweeden",
        models=["model-a", "model-b"],
    )
    assert by_name["francecentral"] == RegionConfig(
        name="francecentral",
        resource="example-france-resource",
        api_key="key-france",
        models=["model-c"],
    )


def test_load_config_raises_on_missing_env_key(models_json, monkeypatch):
    monkeypatch.delenv("AZURE_KEY_SWEEDEN", raising=False)

    with pytest.raises(RuntimeError, match="AZURE_KEY_SWEEDEN"):
        load_config(models_json)
