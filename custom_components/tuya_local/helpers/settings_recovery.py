"""Recover explicitly opted-in settings from confirmed local device reports."""

import asyncio
import logging
from time import monotonic

from homeassistant.helpers.storage import Store

_LOGGER = logging.getLogger(__name__)
RETRY_INTERVAL = 30


class SettingsRecovery:
    """Keep durable confirmed values; restore missing DPs without inventing reports."""

    def __init__(self, hass, storage_key, dps, send, pending, running):
        self._hass = hass
        self._store = Store(hass, 1, storage_key)
        self._dps = {dp.id: dp for dp in dps}
        self._send = send
        self._pending = pending
        self._running = running
        self._confirmed = {}
        self._task = None
        self._next_attempt = 0
        self._lock = asyncio.Lock()
        self._dirty = False

    @property
    def configured_ids(self):
        """DPs that require a real response after a complete status query."""
        return set(self._dps)

    def _valid(self, key, value):
        dp = self._dps.get(key)
        if dp is None or dp.rawtype not in ("boolean", "integer"):
            return False
        if type(value) is not dp.type:
            return False
        bounds = dp._config.get("range", {})
        return not bounds or bounds["min"] <= value <= bounds["max"]

    async def async_load(self):
        """Load only settings still allowed by this device's current profile."""
        data = await self._store.async_load()
        if not isinstance(data, dict) or not isinstance(data.get("confirmed"), dict):
            return
        self._confirmed = {
            key: value
            for key, value in data["confirmed"].items()
            if self._valid(key, value)
        }

    async def async_observe(self, report, *, full_poll=False):
        """Persist actual reports, and recover settings missing from a full poll."""
        async with self._lock:
            observed = {
                key: value for key, value in report.items() if self._valid(key, value)
            }
            changed = any(
                key not in self._confirmed or self._confirmed[key] != value
                for key, value in observed.items()
            )
            self._confirmed.update(observed)
            self._dirty |= changed
            if self._dirty:
                try:
                    await self._store.async_save({"confirmed": dict(self._confirmed)})
                except Exception:
                    _LOGGER.exception(
                        "Could not persist confirmed configuration settings"
                    )
                else:
                    self._dirty = False
                    _LOGGER.info(
                        "Saved locally confirmed settings: %s", sorted(observed)
                    )

            missing = set(self._confirmed) - report.keys()
            if (
                full_poll
                and missing
                and self._running()
                and (self._task is None or self._task.done())
                and monotonic() >= self._next_attempt
            ):
                self._next_attempt = monotonic() + RETRY_INTERVAL
                self._task = self._hass.async_create_task(self._async_recover(missing))

    async def _async_recover(self, missing):
        """Send single-DP commands; only receive processing can confirm success."""
        try:
            for key in sorted(missing, key=int):
                if not self._running():
                    return
                # A user's in-flight command must win over recovery.
                if key in self._pending():
                    continue
                value = self._confirmed[key]
                _LOGGER.info("Recovering missing configuration DP %s", key)
                await self._send(key, value)
                await asyncio.sleep(0.25)
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.exception(
                "Configuration recovery failed; will retry after a full poll"
            )

    async def async_stop(self):
        """Stop recovery before unloading or shutting down its device."""
        if self._task is not None and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
