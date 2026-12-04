import asyncio
from datetime import timedelta
import logging
import math

from aiohttp import ClientError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import URL

_LOGGER = logging.getLogger(__name__)


def read_number(hass, entity_id, multipliers):
    state = hass.states.get(entity_id)
    if state is None:
        return None
    scale = multipliers.get(state.attributes.get("unit_of_measurement"))
    if scale is None:
        return None
    try:
        value = float(state.state) * scale
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


async def async_setup_entry(hass, entry):
    session = async_get_clientsession(hass)

    async def send(now):
        payload = {
            "device_id": entry.entry_id,
            "recorded_at": dt_util.as_local(now).isoformat(),
            "power_w": read_number(hass, entry.data["power"], {"W": 1, "kW": 1000}),
            "runtime_today_min": read_number(hass, entry.data["runtime"], {"h": 60, "min": 1}),
        }
        try:
            async with session.post(URL, json=payload, timeout=10, allow_redirects=False,
                                    headers={"Authorization": "Bearer " + entry.data["token"].strip()}) as response:
                if not 200 <= response.status < 300:
                    _LOGGER.warning("Skydelis.lt returned HTTP %s", response.status)
        except (ClientError, asyncio.TimeoutError):
            _LOGGER.warning("Could not reach Skydelis.lt")

    entry.async_on_unload(async_track_time_interval(hass, send, timedelta(minutes=1)))
    return True


async def async_unload_entry(hass, entry):
    return True
