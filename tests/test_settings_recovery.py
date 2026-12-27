"""Prove recovery survives device and HA restarts without faking readback."""

import asyncio
from unittest.mock import AsyncMock

import pytest

from custom_components.tuya_local.helpers.device_config import TuyaDpsConfig
from custom_components.tuya_local.helpers.settings_recovery import SettingsRecovery

VALUES = {"7": 90, "8": 10, "14": True, "15": False, "19": 2000, "21": 1500}


@pytest.fixture
def recovery(hass):
    # Representative settings, independent of any installation's profile.
    dps = [
        TuyaDpsConfig(
            None,
            {
                "id": key,
                "name": "switch" if type(value) is bool else "value",
                "type": "boolean" if type(value) is bool else "integer",
                "restore": True,
                **(
                    {"range": {"min": 0, "max": 100}}
                    if key in ("7", "8")
                    else {"range": {"min": 100, "max": 3000}}
                    if key in ("19", "21")
                    else {}
                ),
            },
        )
        for key, value in VALUES.items()
    ]
    send = AsyncMock()
    return SettingsRecovery(
        hass, "test_settings_recovery", dps, send, dict, lambda: True
    )


async def finish(recovery):
    if recovery._task:
        await recovery._task


async def test_confirmed_values_survive_ha_restart_and_device_reset(hass, recovery):
    """Real HA Store round trip; omitted settings cause individual local commands."""
    await recovery.async_load()
    await recovery.async_observe(VALUES, full_poll=True)
    await finish(recovery)
    recovery._send.assert_not_awaited()
    restored = SettingsRecovery(
        hass,
        "test_settings_recovery",
        recovery._dps.values(),
        AsyncMock(),
        dict,
        lambda: True,
    )
    await restored.async_load()
    assert restored._confirmed == VALUES
    await restored.async_observe({"1": "normal", "2": 63, "22": 61}, full_poll=True)
    await finish(restored)
    assert [call.args for call in restored._send.await_args_list] == list(
        VALUES.items()
    )
    # Sending is not a new observation; a real response remains necessary.
    assert restored._confirmed == VALUES


async def test_missing_or_invalid_store_never_sends_defaults(recovery):
    """Unknown values, wrong types and values outside the raw DP range are ignored."""
    recovery._store.async_load = AsyncMock(
        return_value={
            "confirmed": {
                "7": -1,
                "8": True,
                "14": 0,
                "15": "true",
                "19": 99999,
                "21": None,
                "999": 1,
            }
        }
    )
    await recovery.async_load()
    await recovery.async_observe({"1": "normal"}, full_poll=True)
    await finish(recovery)
    assert recovery._confirmed == {}
    recovery._send.assert_not_awaited()


async def test_pending_user_command_wins_and_live_report_updates_store(recovery):
    await recovery.async_observe(VALUES)
    recovery._pending = lambda: {"7": {"value": 95}}
    await recovery.async_observe(
        {k: v for k, v in VALUES.items() if k != "7"}, full_poll=True
    )
    await finish(recovery)
    recovery._send.assert_not_awaited()
    await recovery.async_observe({"7": 95})
    assert (await recovery._store.async_load())["confirmed"]["7"] == 95


async def test_recovery_is_rate_limited_and_cancellable(recovery):
    await recovery.async_observe(VALUES)
    recovery._send = AsyncMock(side_effect=asyncio.CancelledError)
    await recovery.async_observe({}, full_poll=True)
    await recovery.async_stop()
    assert recovery._task.done()
    count = recovery._send.await_count
    await recovery.async_observe({}, full_poll=True)
    if not recovery._task.cancelled():
        await finish(recovery)
    assert recovery._send.await_count == count


async def test_partial_reports_dont_trigger_rewrites_and_reported_values_win(recovery):
    await recovery.async_observe(VALUES)
    await recovery.async_observe({"2": 65})
    recovery._send.assert_not_awaited()
    changed = VALUES | {"7": 90}
    await recovery.async_observe(changed, full_poll=True)
    await finish(recovery)
    recovery._send.assert_not_awaited()
    assert recovery._confirmed["7"] == 90


async def test_send_failure_retries_later_without_inventing_values(recovery):
    await recovery.async_observe(VALUES)
    recovery._send = AsyncMock(side_effect=OSError("offline"))
    await recovery.async_observe({}, full_poll=True)
    await finish(recovery)
    assert recovery._confirmed == VALUES
    recovery._next_attempt = 0
    recovery._send = AsyncMock()
    await recovery.async_observe({}, full_poll=True)
    await finish(recovery)
    assert recovery._send.await_count == 6


async def test_storage_failure_does_not_break_reports_and_is_retried(recovery):
    save = recovery._store.async_save
    recovery._store.async_save = AsyncMock(side_effect=OSError("disk unavailable"))
    await recovery.async_observe(VALUES)
    assert recovery._dirty
    recovery._store.async_save = save
    await recovery.async_observe(VALUES)
    assert not recovery._dirty
    assert (await recovery._store.async_load())["confirmed"] == VALUES
