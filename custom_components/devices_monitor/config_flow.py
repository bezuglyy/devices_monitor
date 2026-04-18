from __future__ import annotations

import json
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)

from .const import *


def _as_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str):
        return [p.strip() for p in value.replace("\r", "").split("\n") if p.strip()]
    return []


def _dump_thresholds(value: Any) -> str:
    if value in (None, "", {}):
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        try:
            return json.dumps(value, ensure_ascii=False, indent=2)
        except TypeError:
            return ""
    return ""


def _validate_thresholds(raw: Any) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("must be an object")
    normalized: dict[str, float] = {}
    for key, value in data.items():
        normalized[str(key)] = float(value)
    return json.dumps(normalized, ensure_ascii=False, indent=2)


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1
    MINOR_VERSION = 6

    async def async_step_user(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(title="Монитор устройств", data=user_input)

        schema = vol.Schema(
            {
                vol.Required(CONF_MODE, default=DEFAULT_MODE): SelectSelector(
                    SelectSelectorConfig(
                        options=[
                            {"value": "switches", "label": "Только выключатели/свет"},
                            {"value": "sensors", "label": "Только сенсоры"},
                            {"value": "both", "label": "Выключатели и сенсоры"},
                        ],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Required(CONF_INTERVAL, default=DEFAULT_INTERVAL): NumberSelector(
                    NumberSelectorConfig(min=1, max=120, mode="slider", unit_of_measurement="мин")
                ),
                vol.Optional(CONF_SWITCHES_REPORT_SCHEDULE, default="09:00\n21:00"): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
                vol.Optional(CONF_SENSORS_REPORT_SCHEDULE, default="08:00\n20:00"): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    @staticmethod
    def async_get_options_flow(config_entry):
        return OptionsFlow(config_entry)


class OptionsFlow(config_entries.OptionsFlow):
    def __init__(self, entry):
        self.entry = entry

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            try:
                user_input[CONF_SENSORS_THRESHOLDS] = _validate_thresholds(user_input.get(CONF_SENSORS_THRESHOLDS, ""))
            except Exception:
                return self.async_show_form(
                    step_id="init",
                    data_schema=self._build_schema(user_input),
                    errors={CONF_SENSORS_THRESHOLDS: "invalid_json"},
                )

            for key in (
                CONF_SWITCHES_NOTIFY_ON,
                CONF_SWITCHES_NOTIFY_OFF,
                CONF_SWITCHES_NOTIFY_REPORT,
                CONF_SENSORS_NOTIFY_ON,
                CONF_SENSORS_NOTIFY_OFF,
                CONF_SENSORS_NOTIFY_ALERTS,
                CONF_SENSORS_NOTIFY_TTS,
            ):
                user_input[key] = _as_list(user_input.get(key, ""))

            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(step_id="init", data_schema=self._build_schema())

    def _get(self, key: str, default=None):
        return self.entry.options.get(key, self.entry.data.get(key, default))

    def _build_schema(self, data_override: dict[str, Any] | None = None) -> vol.Schema:
        data = data_override or {}
        get = lambda key, default=None: data.get(key, self._get(key, default))

        return vol.Schema(
            {
                vol.Optional(CONF_INTERVAL, default=get(CONF_INTERVAL, DEFAULT_INTERVAL)): NumberSelector(
                    NumberSelectorConfig(min=1, max=120, mode="slider", unit_of_measurement="мин")
                ),
                vol.Optional(CONF_SWITCHES_LIST, default=get(CONF_SWITCHES_LIST, [])): EntitySelector(
                    EntitySelectorConfig(domain=["switch", "light"], multiple=True)
                ),
                vol.Optional(CONF_SENSORS_BINARY, default=get(CONF_SENSORS_BINARY, [])): EntitySelector(
                    EntitySelectorConfig(domain=["binary_sensor"], multiple=True)
                ),
                vol.Optional(CONF_SENSORS_THRESHOLDS, default=_dump_thresholds(get(CONF_SENSORS_THRESHOLDS, ""))): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
                vol.Optional(CONF_SWITCHES_NOTIFY_ON, default="\n".join(_as_list(get(CONF_SWITCHES_NOTIFY_ON, [])))): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
                vol.Optional(CONF_SWITCHES_NOTIFY_OFF, default="\n".join(_as_list(get(CONF_SWITCHES_NOTIFY_OFF, [])))): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
                vol.Optional(CONF_SWITCHES_NOTIFY_REPORT, default="\n".join(_as_list(get(CONF_SWITCHES_NOTIFY_REPORT, [])))): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
                vol.Optional(CONF_SENSORS_NOTIFY_ON, default="\n".join(_as_list(get(CONF_SENSORS_NOTIFY_ON, [])))): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
                vol.Optional(CONF_SENSORS_NOTIFY_OFF, default="\n".join(_as_list(get(CONF_SENSORS_NOTIFY_OFF, [])))): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
                vol.Optional(CONF_SENSORS_NOTIFY_ALERTS, default="\n".join(_as_list(get(CONF_SENSORS_NOTIFY_ALERTS, [])))): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
                vol.Optional(CONF_SENSORS_NOTIFY_TTS, default="\n".join(_as_list(get(CONF_SENSORS_NOTIFY_TTS, [])))): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
                vol.Optional(CONF_TELEGRAM_CHAT_ID, default=get(CONF_TELEGRAM_CHAT_ID, "")): TextSelector(
                    TextSelectorConfig(multiline=False)
                ),
                vol.Optional(CONF_NOTIFICATION_TITLE, default=get(CONF_NOTIFICATION_TITLE, DEFAULT_NOTIFICATION_TITLE)): TextSelector(),
                vol.Optional(CONF_REPORT_TITLE, default=get(CONF_REPORT_TITLE, DEFAULT_REPORT_TITLE)): TextSelector(),
                vol.Optional(CONF_SWITCHES_NOTIFY_COOLDOWN, default=get(CONF_SWITCHES_NOTIFY_COOLDOWN, 0)): NumberSelector(
                    NumberSelectorConfig(min=0, max=120, mode="slider", unit_of_measurement="мин")
                ),
                vol.Optional(CONF_SENSORS_NOTIFY_COOLDOWN, default=get(CONF_SENSORS_NOTIFY_COOLDOWN, 0)): NumberSelector(
                    NumberSelectorConfig(min=0, max=120, mode="slider", unit_of_measurement="мин")
                ),
                vol.Optional(CONF_THRESHOLDS_NOTIFY_COOLDOWN, default=get(CONF_THRESHOLDS_NOTIFY_COOLDOWN, 0)): NumberSelector(
                    NumberSelectorConfig(min=0, max=120, mode="slider", unit_of_measurement="мин")
                ),
                vol.Optional(CONF_SWITCH_ON_TEMPLATE, default=get(CONF_SWITCH_ON_TEMPLATE, DEFAULT_SWITCH_ON_TEMPLATE)): TextSelector(),
                vol.Optional(CONF_SWITCH_OFF_TEMPLATE, default=get(CONF_SWITCH_OFF_TEMPLATE, DEFAULT_SWITCH_OFF_TEMPLATE)): TextSelector(),
                vol.Optional(CONF_SENSOR_ON_TEMPLATE, default=get(CONF_SENSOR_ON_TEMPLATE, DEFAULT_SENSOR_ON_TEMPLATE)): TextSelector(),
                vol.Optional(CONF_SENSOR_OFF_TEMPLATE, default=get(CONF_SENSOR_OFF_TEMPLATE, DEFAULT_SENSOR_OFF_TEMPLATE)): TextSelector(),
                vol.Optional(CONF_SENSOR_ALERT_TEMPLATE, default=get(CONF_SENSOR_ALERT_TEMPLATE, DEFAULT_SENSOR_ALERT_TEMPLATE)): TextSelector(),
                vol.Optional(CONF_THRESHOLD_HIGH_TEMPLATE, default=get(CONF_THRESHOLD_HIGH_TEMPLATE, DEFAULT_THRESHOLD_HIGH_TEMPLATE)): TextSelector(),
                vol.Optional(CONF_THRESHOLD_RECOVERY_TEMPLATE, default=get(CONF_THRESHOLD_RECOVERY_TEMPLATE, DEFAULT_THRESHOLD_RECOVERY_TEMPLATE)): TextSelector(),
                vol.Optional(CONF_SWITCHES_REPORT_SCHEDULE, default=get(CONF_SWITCHES_REPORT_SCHEDULE, "09:00\n21:00")): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
                vol.Optional(CONF_SENSORS_REPORT_SCHEDULE, default=get(CONF_SENSORS_REPORT_SCHEDULE, "08:00\n20:00")): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
            }
        )
