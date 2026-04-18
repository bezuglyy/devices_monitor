from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .devices_monitor import (
    async_register_services,
    async_setup_runtime,
    async_unregister_services,
    async_unload_runtime,
)

_LOGGER = logging.getLogger(__name__)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    hass.data.setdefault(DOMAIN, {})
    await async_register_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hass.data.setdefault(DOMAIN, {})
    await async_register_services(hass)
    return await async_setup_runtime(hass, entry)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await async_unload_runtime(hass, entry)
    await async_unregister_services(hass)
    return ok


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    version = entry.version
    minor_version = getattr(entry, "minor_version", 1)
    _LOGGER.info(
        "Migrating devices_monitor entry %s from version=%s minor=%s",
        entry.entry_id,
        version,
        minor_version,
    )

    data = {**entry.data}
    options = {**entry.options}

    if "notify_cooldown" in options:
        cooldown = options.pop("notify_cooldown")
        options.setdefault("switches_notify_cooldown", cooldown)
        options.setdefault("sensors_notify_cooldown", cooldown)
        options.setdefault("thresholds_notify_cooldown", cooldown)

    hass.config_entries.async_update_entry(
        entry,
        data=data,
        options=options,
        version=1,
        minor_version=6,
    )
    return True
