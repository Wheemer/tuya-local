"""Keep existing downstream entity interfaces intact when upstream is merged."""

import json
from pathlib import Path

import pytest

from custom_components.tuya_local.helpers.device_config import get_config

CONTRACTS = json.loads(
    (Path(__file__).parent / "fixtures/downstream_compatibility.json").read_text()
)


@pytest.mark.parametrize("profile,expected", CONTRACTS.items())
def test_existing_entity_interfaces_survive_updates(profile, expected):
    config = get_config(profile)
    assert config is not None, f"Required compatibility profile removed: {profile}"
    actual = {
        (e.entity, e.unique_id("compatibility_contract_device")): {
            str(dp.id) + ":" + dp.name for dp in e.dps()
        }
        for e in config.all_entities()
    }
    for entity in expected:
        key = (entity["platform"], entity["unique_id"])
        assert key in actual, f"Existing entity interface changed: {profile} {key}"
        assert set(entity["dps"]) <= actual[key], (
            f"Existing datapoints removed: {profile} {key}"
        )
