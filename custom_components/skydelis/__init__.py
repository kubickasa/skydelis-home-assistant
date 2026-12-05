import asyncio
from collections import deque
from datetime import timedelta
import logging
import math
from uuid import uuid4

from aiohttp import ClientError
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import URL
from .meter import Meter

_LOGGER = logging.getLogger(__name__)


def number(state, scales):
    if state is None:
        return None
    scale = scales.get(state.attributes.get("unit_of_measurement"))
    if scale is None:
        return None
    try:
        value = float(state.state) * scale
    except (ValueError, TypeError):
        return None
    return value if math.isfinite(value) else None


async def async_setup_entry(hass, entry):
    if "power" not in entry.data:
        for device in hass.config_entries.async_entries(entry.domain):
            if "power" in device.data and device.data.get("token", "").strip() == entry.data["token"]:
                data = dict(device.data)
                data.pop("token")
                hass.config_entries.async_update_entry(device, data={**data, "account_id": entry.entry_id})
        return True
    store = Store(hass, 1, f"skydelis.{entry.entry_id}")
    saved = await store.async_load() or {}
    pending = deque(saved.get("pending", []))
    meter = Meter(entry.data.get("threshold", 5), saved)
    session = async_get_clientsession(hass)
    power = entry.data["power"]
    worker = None
    stopped = False

    def snapshot():
        return {**meter.snapshot(), "pending": list(pending)}

    async def flush():
        while pending and not stopped:
            await store.async_save(snapshot())
            source = (hass.config_entries.async_get_entry(entry.data["account_id"])
                      if "account_id" in entry.data else entry)
            if source is None or source.disabled_by is not None:
                return
            headers = {"Authorization": "Bearer " + source.data["token"].strip()}
            try:
                async with session.post(URL, json=pending[0], headers=headers,
                                        timeout=10, allow_redirects=False) as response:
                    if not 200 <= response.status < 300:
                        _LOGGER.warning("Skydelis.lt returned HTTP %s", response.status)
                        return
            except (ClientError, asyncio.TimeoutError):
                _LOGGER.warning("Skydelis.lt unavailable; retrying on next observation")
                return
            pending.popleft()
        await store.async_save(snapshot())

    @callback
    def observe(now, state, heartbeat=False):
        nonlocal worker
        rows = meter.observe(dt_util.as_local(now), number(state, {"W": 1, "kW": 1000}), heartbeat)
        for row in rows:
            if "runtime" in entry.data:
                legacy = number(hass.states.get(entry.data["runtime"]), {"h": 60, "min": 1})
                if legacy is not None:
                    row["runtime_today_min"] = legacy
            name = state.attributes.get("friendly_name") if state is not None else None
            pending.append({**row, "device_id": entry.entry_id, "event_id": uuid4().hex,
                            "entity_id": power, "sensor_name": name or power})
        if rows and (worker is None or worker.done()):
            worker = hass.async_create_task(flush())

    @callback
    def changed(event):
        observe(event.time_fired, event.data["new_state"])

    @callback
    def heartbeat(now):
        observe(now, hass.states.get(power), True)

    async def stop():
        nonlocal stopped
        stopped = True
        if worker and not worker.done():
            await worker
        await store.async_save(snapshot())

    hass.data.setdefault("skydelis", {})[entry.entry_id] = stop
    entry.async_on_unload(async_track_state_change_event(hass, [power], changed))
    entry.async_on_unload(async_track_time_interval(hass, heartbeat, timedelta(minutes=1)))
    heartbeat(dt_util.utcnow())
    return True


async def async_unload_entry(hass, entry):
    if "power" in entry.data:
        await hass.data["skydelis"].pop(entry.entry_id)()
    return True
