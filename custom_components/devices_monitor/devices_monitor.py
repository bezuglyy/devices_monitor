from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State, callback
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval

from .const import *

_LOGGER = logging.getLogger(__name__)


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str):
        return [v.strip() for v in value.replace("\r", "").split("\n") if v.strip()]
    return []


def _as_int(value: Any, default: int = 0, minimum: int | None = None, maximum: int | None = None) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError):
        result = default
    if minimum is not None:
        result = max(minimum, result)
    if maximum is not None:
        result = min(maximum, result)
    return result


def _parse_thresholds(raw: Any) -> dict[str, float]:
    if raw in (None, "", {}):
        return {}
    if isinstance(raw, dict):
        result: dict[str, float] = {}
        for key, value in raw.items():
            try:
                result[str(key)] = float(value)
            except (TypeError, ValueError):
                _LOGGER.warning("Invalid threshold value for %s: %r", key, value)
        return result
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return {}
        try:
            return _parse_thresholds(json.loads(text))
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Invalid thresholds JSON: %s", err)
            return {}
    return {}


def _parse_chat_ids(raw: Any) -> list[int]:
    if raw in (None, "", []):
        return []
    if isinstance(raw, int):
        return [raw]
    if isinstance(raw, list):
        result: list[int] = []
        for item in raw:
            try:
                result.append(int(item))
            except (TypeError, ValueError):
                _LOGGER.warning("Invalid telegram chat id in list: %r", item)
        return result
    if isinstance(raw, str):
        result: list[int] = []
        for part in raw.replace("\r", "").replace("\n", ",").split(","):
            part = part.strip()
            if not part:
                continue
            try:
                result.append(int(part))
            except ValueError:
                _LOGGER.warning("Invalid telegram chat id: %s", part)
        return result
    return []


def _friendly_name(state: State | None, entity_id: str) -> str:
    if state is None:
        return entity_id
    return str(state.attributes.get("friendly_name") or entity_id)


def _unit_of_measurement(state: State | None) -> str:
    if state is None:
        return ""
    return str(state.attributes.get("unit_of_measurement") or "")


def _safe_float(value: Any) -> float | None:
    if value in (None, "", STATE_UNKNOWN, STATE_UNAVAILABLE):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _state_key(state: State | None) -> str:
    return state.state if state is not None else STATE_UNKNOWN


def _build_context(entity_id: str, old_state: State | None, new_state: State | None, threshold: float | None = None) -> dict[str, Any]:
    active = new_state or old_state
    value = _safe_float(active.state if active else None)
    return {
        "name": _friendly_name(active, entity_id),
        "friendly_name": _friendly_name(active, entity_id),
        "entity_id": entity_id,
        "state": _state_key(active),
        "old_state": _state_key(old_state),
        "new_state": _state_key(new_state),
        "value": "" if value is None else value,
        "threshold": "" if threshold is None else threshold,
        "unit": _unit_of_measurement(active),
    }


def _render_template(template_text: str, context: dict[str, Any], fallback: str) -> str:
    text = (template_text or "").strip()
    if not text:
        return fallback
    try:
        return text.format(**context)
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("Template render error for '%s': %s", text, err)
        return fallback


@dataclass
class MonitorRuntime:
    hass: HomeAssistant
    entry_id: str
    config: dict[str, Any]
    switches: list[str] = field(default_factory=list)
    binary_sensors: list[str] = field(default_factory=list)
    thresholds: dict[str, float] = field(default_factory=dict)
    switches_notify_on: list[str] = field(default_factory=list)
    switches_notify_off: list[str] = field(default_factory=list)
    switches_notify_report: list[str] = field(default_factory=list)
    sensors_notify_on: list[str] = field(default_factory=list)
    sensors_notify_off: list[str] = field(default_factory=list)
    sensors_notify_alerts: list[str] = field(default_factory=list)
    sensors_notify_tts: list[str] = field(default_factory=list)
    telegram_chat_ids: list[int] = field(default_factory=list)
    notification_title: str = DEFAULT_NOTIFICATION_TITLE
    report_title: str = DEFAULT_REPORT_TITLE
    switch_on_template: str = DEFAULT_SWITCH_ON_TEMPLATE
    switch_off_template: str = DEFAULT_SWITCH_OFF_TEMPLATE
    sensor_on_template: str = DEFAULT_SENSOR_ON_TEMPLATE
    sensor_off_template: str = DEFAULT_SENSOR_OFF_TEMPLATE
    sensor_alert_template: str = DEFAULT_SENSOR_ALERT_TEMPLATE
    threshold_high_template: str = DEFAULT_THRESHOLD_HIGH_TEMPLATE
    threshold_recovery_template: str = DEFAULT_THRESHOLD_RECOVERY_TEMPLATE
    interval_minutes: int = DEFAULT_INTERVAL
    switches_notify_cooldown: int = 0
    sensors_notify_cooldown: int = 0
    thresholds_notify_cooldown: int = 0
    unsub_interval: Callable[[], None] | None = None
    unsubs_state: list[Callable[[], None]] = field(default_factory=list)
    last_states: dict[str, str] = field(default_factory=dict)
    threshold_alerted: dict[str, bool] = field(default_factory=dict)
    last_sent: dict[tuple[str, str], datetime] = field(default_factory=dict)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    @property
    def watched_entities(self) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for entity_id in [*self.switches, *self.binary_sensors, *self.thresholds.keys()]:
            if entity_id not in seen:
                seen.add(entity_id)
                result.append(entity_id)
        return result


def _load_runtime_config(hass: HomeAssistant, entry) -> MonitorRuntime:
    merged = {**entry.data, **entry.options}
    return MonitorRuntime(
        hass=hass,
        entry_id=entry.entry_id,
        config=merged,
        switches=_as_list(merged.get(CONF_SWITCHES_LIST)),
        binary_sensors=_as_list(merged.get(CONF_SENSORS_BINARY)),
        thresholds=_parse_thresholds(merged.get(CONF_SENSORS_THRESHOLDS)),
        switches_notify_on=_as_list(merged.get(CONF_SWITCHES_NOTIFY_ON)),
        switches_notify_off=_as_list(merged.get(CONF_SWITCHES_NOTIFY_OFF)),
        switches_notify_report=_as_list(merged.get(CONF_SWITCHES_NOTIFY_REPORT)),
        sensors_notify_on=_as_list(merged.get(CONF_SENSORS_NOTIFY_ON)),
        sensors_notify_off=_as_list(merged.get(CONF_SENSORS_NOTIFY_OFF)),
        sensors_notify_alerts=_as_list(merged.get(CONF_SENSORS_NOTIFY_ALERTS)),
        sensors_notify_tts=_as_list(merged.get(CONF_SENSORS_NOTIFY_TTS)),
        telegram_chat_ids=_parse_chat_ids(merged.get(CONF_TELEGRAM_CHAT_ID)),
        notification_title=str(merged.get(CONF_NOTIFICATION_TITLE) or DEFAULT_NOTIFICATION_TITLE),
        report_title=str(merged.get(CONF_REPORT_TITLE) or DEFAULT_REPORT_TITLE),
        switch_on_template=str(merged.get(CONF_SWITCH_ON_TEMPLATE) or DEFAULT_SWITCH_ON_TEMPLATE),
        switch_off_template=str(merged.get(CONF_SWITCH_OFF_TEMPLATE) or DEFAULT_SWITCH_OFF_TEMPLATE),
        sensor_on_template=str(merged.get(CONF_SENSOR_ON_TEMPLATE) or DEFAULT_SENSOR_ON_TEMPLATE),
        sensor_off_template=str(merged.get(CONF_SENSOR_OFF_TEMPLATE) or DEFAULT_SENSOR_OFF_TEMPLATE),
        sensor_alert_template=str(merged.get(CONF_SENSOR_ALERT_TEMPLATE) or DEFAULT_SENSOR_ALERT_TEMPLATE),
        threshold_high_template=str(merged.get(CONF_THRESHOLD_HIGH_TEMPLATE) or DEFAULT_THRESHOLD_HIGH_TEMPLATE),
        threshold_recovery_template=str(merged.get(CONF_THRESHOLD_RECOVERY_TEMPLATE) or DEFAULT_THRESHOLD_RECOVERY_TEMPLATE),
        interval_minutes=_as_int(merged.get(CONF_INTERVAL), DEFAULT_INTERVAL, 1, 120),
        switches_notify_cooldown=_as_int(merged.get(CONF_SWITCHES_NOTIFY_COOLDOWN), 0, 0, 120),
        sensors_notify_cooldown=_as_int(merged.get(CONF_SENSORS_NOTIFY_COOLDOWN), 0, 0, 120),
        thresholds_notify_cooldown=_as_int(merged.get(CONF_THRESHOLDS_NOTIFY_COOLDOWN), 0, 0, 120),
    )


async def async_setup_runtime(hass: HomeAssistant, entry) -> bool:
    runtime = _load_runtime_config(hass, entry)
    hass.data.setdefault(RUNTIME_KEY, {})
    hass.data[RUNTIME_KEY][entry.entry_id] = runtime

    for entity_id in runtime.watched_entities:
        state = hass.states.get(entity_id)
        runtime.last_states[entity_id] = _state_key(state)
        if entity_id in runtime.thresholds:
            current = _safe_float(state.state if state else None)
            threshold = runtime.thresholds[entity_id]
            runtime.threshold_alerted[entity_id] = current is not None and current >= threshold

    _register_state_listeners(runtime)
    _register_interval_listener(runtime)
    _LOGGER.info("Devices Monitor runtime started for %s", entry.entry_id)
    return True


async def async_unload_runtime(hass: HomeAssistant, entry) -> bool:
    runtime: MonitorRuntime | None = hass.data.get(RUNTIME_KEY, {}).pop(entry.entry_id, None)
    if runtime is None:
        return True
    if runtime.unsub_interval:
        runtime.unsub_interval()
        runtime.unsub_interval = None
    for unsub in runtime.unsubs_state:
        unsub()
    runtime.unsubs_state.clear()
    _LOGGER.info("Devices Monitor runtime stopped for %s", entry.entry_id)
    return True


def _register_state_listeners(runtime: MonitorRuntime) -> None:
    @callback
    def _state_listener(event) -> None:
        entity_id = event.data.get("entity_id")
        old_state = event.data.get("old_state")
        new_state = event.data.get("new_state")
        runtime.hass.async_create_task(_process_entity_change(runtime, entity_id, old_state, new_state, source="event"))

    for entity_id in runtime.watched_entities:
        unsub = async_track_state_change_event(runtime.hass, [entity_id], _state_listener)
        runtime.unsubs_state.append(unsub)


def _register_interval_listener(runtime: MonitorRuntime) -> None:
    if runtime.unsub_interval:
        runtime.unsub_interval()

    @callback
    def _handle_interval(_now) -> None:
        runtime.hass.async_create_task(_run_interval_check(runtime))

    runtime.unsub_interval = async_track_time_interval(
        runtime.hass,
        _handle_interval,
        timedelta(minutes=runtime.interval_minutes),
    )


async def _run_interval_check(runtime: MonitorRuntime) -> None:
    async with runtime.lock:
        changes: list[tuple[str, State | None, State | None]] = []
        threshold_checks: list[tuple[str, State | None]] = []
        for entity_id in runtime.watched_entities:
            current = runtime.hass.states.get(entity_id)
            old_value = runtime.last_states.get(entity_id, STATE_UNKNOWN)
            new_value = _state_key(current)
            if old_value != new_value:
                old_state = State(entity_id, old_value) if old_value not in (STATE_UNKNOWN, "") else None
                runtime.last_states[entity_id] = new_value
                changes.append((entity_id, old_state, current))
            else:
                threshold_checks.append((entity_id, current))

    for entity_id, old_state, current in changes:
        await _process_entity_change(runtime, entity_id, old_state, current, source="interval")
    for entity_id, current in threshold_checks:
        await _check_threshold(runtime, entity_id, current, source="interval")


async def _process_entity_change(runtime: MonitorRuntime, entity_id: str, old_state: State | None, new_state: State | None, source: str) -> None:
    if not entity_id:
        return
    async with runtime.lock:
        runtime.last_states[entity_id] = _state_key(new_state)
    new_value = _state_key(new_state)
    if new_value in (STATE_UNKNOWN, STATE_UNAVAILABLE):
        return
    if entity_id in runtime.switches:
        await _handle_switch_change(runtime, entity_id, old_state, new_state, source)
    if entity_id in runtime.binary_sensors:
        await _handle_binary_sensor_change(runtime, entity_id, old_state, new_state, source)
    if entity_id in runtime.thresholds:
        await _check_threshold(runtime, entity_id, new_state, source)


async def _handle_switch_change(runtime: MonitorRuntime, entity_id: str, old_state: State | None, new_state: State | None, source: str) -> None:
    old_value = _state_key(old_state)
    new_value = _state_key(new_state)
    if old_value == new_value:
        return
    context = _build_context(entity_id, old_state, new_state)
    if new_value == STATE_ON:
        message = _render_template(runtime.switch_on_template, context, f"{context['name']}: включено")
        await _notify_many(runtime, runtime.switches_notify_on, title=runtime.notification_title, message=message, dedup_key=(entity_id, "switch_on"), cooldown_minutes=runtime.switches_notify_cooldown)
    elif new_value == STATE_OFF:
        message = _render_template(runtime.switch_off_template, context, f"{context['name']}: выключено")
        await _notify_many(runtime, runtime.switches_notify_off, title=runtime.notification_title, message=message, dedup_key=(entity_id, "switch_off"), cooldown_minutes=runtime.switches_notify_cooldown)
    _LOGGER.debug("Processed switch change [%s]: %s -> %s (%s)", entity_id, old_value, new_value, source)


async def _handle_binary_sensor_change(runtime: MonitorRuntime, entity_id: str, old_state: State | None, new_state: State | None, source: str) -> None:
    old_value = _state_key(old_state)
    new_value = _state_key(new_state)
    if old_value == new_value:
        return
    context = _build_context(entity_id, old_state, new_state)
    if new_value == STATE_ON:
        message = _render_template(runtime.sensor_on_template, context, f"{context['name']}: активен")
        await _notify_many(runtime, runtime.sensors_notify_on, title=runtime.notification_title, message=message, dedup_key=(entity_id, "sensor_on"), cooldown_minutes=runtime.sensors_notify_cooldown)
        alert_message = _render_template(runtime.sensor_alert_template, context, f"Тревога: {context['name']} = {new_value}")
        await _notify_many(runtime, runtime.sensors_notify_alerts, title=runtime.notification_title, message=alert_message, dedup_key=(entity_id, "sensor_alert"), cooldown_minutes=runtime.sensors_notify_cooldown)
        await _notify_many(runtime, runtime.sensors_notify_tts, title=runtime.notification_title, message=alert_message, dedup_key=(entity_id, "sensor_alert_tts"), cooldown_minutes=runtime.sensors_notify_cooldown)
    elif new_value == STATE_OFF:
        message = _render_template(runtime.sensor_off_template, context, f"{context['name']}: неактивен")
        await _notify_many(runtime, runtime.sensors_notify_off, title=runtime.notification_title, message=message, dedup_key=(entity_id, "sensor_off"), cooldown_minutes=runtime.sensors_notify_cooldown)
    _LOGGER.debug("Processed binary sensor change [%s]: %s -> %s (%s)", entity_id, old_value, new_value, source)


async def _check_threshold(runtime: MonitorRuntime, entity_id: str, state: State | None, source: str) -> None:
    if entity_id not in runtime.thresholds or state is None:
        return
    value = _safe_float(state.state)
    if value is None:
        return
    threshold = runtime.thresholds[entity_id]
    was_alerted = runtime.threshold_alerted.get(entity_id, False)
    is_alerted = value >= threshold
    runtime.threshold_alerted[entity_id] = is_alerted
    context = _build_context(entity_id, None, state, threshold=threshold)
    if is_alerted and not was_alerted:
        message = _render_template(runtime.threshold_high_template, context, f"{context['name']}: {value}{context['unit']} >= {threshold}")
        await _notify_many(runtime, runtime.sensors_notify_alerts, title=runtime.notification_title, message=message, dedup_key=(entity_id, "threshold_high"), cooldown_minutes=runtime.thresholds_notify_cooldown)
        await _notify_many(runtime, runtime.sensors_notify_tts, title=runtime.notification_title, message=message, dedup_key=(entity_id, "threshold_high_tts"), cooldown_minutes=runtime.thresholds_notify_cooldown)
        _LOGGER.debug("Threshold alert [%s]: %s >= %s (%s)", entity_id, value, threshold, source)
    elif not is_alerted and was_alerted:
        message = _render_template(runtime.threshold_recovery_template, context, f"{context['name']}: значение вернулось в норму ({value}{context['unit']})")
        await _notify_many(runtime, runtime.sensors_notify_off, title=runtime.notification_title, message=message, dedup_key=(entity_id, "threshold_recovery"), cooldown_minutes=runtime.thresholds_notify_cooldown)
        _LOGGER.debug("Threshold recovery [%s]: %s < %s (%s)", entity_id, value, threshold, source)


async def _notify_many(runtime: MonitorRuntime, services: list[str], *, title: str, message: str, dedup_key: tuple[str, str], cooldown_minutes: int) -> None:
    if not services or not message.strip():
        return
    if _is_suppressed(runtime, dedup_key, cooldown_minutes):
        _LOGGER.debug("Notification suppressed by cooldown: %s", dedup_key)
        return
    for service_name in services:
        await _notify_service(runtime, service_name, title, message)
    runtime.last_sent[dedup_key] = datetime.utcnow()


def _is_suppressed(runtime: MonitorRuntime, dedup_key: tuple[str, str], cooldown_minutes: int) -> bool:
    if cooldown_minutes <= 0:
        return False
    last_time = runtime.last_sent.get(dedup_key)
    if last_time is None:
        return False
    return datetime.utcnow() - last_time < timedelta(minutes=cooldown_minutes)


async def _notify_service(runtime: MonitorRuntime, service_name: str, title: str, message: str) -> None:
    hass = runtime.hass
    if "." not in service_name:
        _LOGGER.warning("Invalid notify service format: %s", service_name)
        return
    domain, service = service_name.split(".", 1)
    try:
        if domain == "notify":
            await hass.services.async_call(domain, service, {"title": title, "message": message}, blocking=True)
            return
        if domain == "telegram_bot" and service == "send_message":
            if not runtime.telegram_chat_ids:
                _LOGGER.warning(
                    "Service %s configured, but telegram_chat_id is empty. Add chat id in integration options.",
                    service_name,
                )
                return
            data = {
                "target": runtime.telegram_chat_ids,
                "title": title,
                "message": message,
            }
            await hass.services.async_call(domain, service, data, blocking=True)
            return
        await hass.services.async_call(domain, service, {"title": title, "message": message}, blocking=True)
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("Failed to call notify service %s: %s", service_name, err)


async def _build_report(runtime: MonitorRuntime, target: str = "both") -> str:
    lines: list[str] = []
    if target in ("both", "switches") and runtime.switches:
        lines.append("Выключатели/свет:")
        for entity_id in runtime.switches:
            state = runtime.hass.states.get(entity_id)
            lines.append(f"- {_friendly_name(state, entity_id)}: {_state_key(state)}")
    if target in ("both", "sensors") and runtime.binary_sensors:
        if lines:
            lines.append("")
        lines.append("Бинарные сенсоры:")
        for entity_id in runtime.binary_sensors:
            state = runtime.hass.states.get(entity_id)
            lines.append(f"- {_friendly_name(state, entity_id)}: {_state_key(state)}")
    if target in ("both", "sensors") and runtime.thresholds:
        if lines:
            lines.append("")
        lines.append("Пороговые сенсоры:")
        for entity_id, threshold in runtime.thresholds.items():
            state = runtime.hass.states.get(entity_id)
            lines.append(f"- {_friendly_name(state, entity_id)}: {_state_key(state)}{_unit_of_measurement(state)} (порог: {threshold})")
    return "\n".join(lines) if lines else "Нет данных для отчёта."


async def async_register_services(hass: HomeAssistant) -> None:
    if hass.data.get(SERVICES_KEY):
        return

    async def _handle_test_switches(call) -> None:
        for runtime in hass.data.get(RUNTIME_KEY, {}).values():
            await _notify_many(
                runtime,
                runtime.switches_notify_on or runtime.switches_notify_off or runtime.switches_notify_report,
                title="Devices Monitor",
                message="Тест уведомлений выключателей",
                dedup_key=(runtime.entry_id, "test_switches"),
                cooldown_minutes=0,
            )

    async def _handle_test_sensors(call) -> None:
        for runtime in hass.data.get(RUNTIME_KEY, {}).values():
            await _notify_many(
                runtime,
                runtime.sensors_notify_on or runtime.sensors_notify_alerts or runtime.sensors_notify_off,
                title="Devices Monitor",
                message="Тест уведомлений сенсоров",
                dedup_key=(runtime.entry_id, "test_sensors"),
                cooldown_minutes=0,
            )

    async def _handle_send_report(call) -> None:
        target = call.data.get("target", "both")
        for runtime in hass.data.get(RUNTIME_KEY, {}).values():
            report = await _build_report(runtime, target=target)
            targets = runtime.switches_notify_report or runtime.switches_notify_on or runtime.sensors_notify_alerts or runtime.sensors_notify_on
            await _notify_many(
                runtime,
                targets,
                title=runtime.report_title,
                message=report,
                dedup_key=(runtime.entry_id, f"report_{target}"),
                cooldown_minutes=0,
            )

    hass.services.async_register(DOMAIN, SERVICE_TEST_SWITCHES_NOTIFY, _handle_test_switches)
    hass.services.async_register(DOMAIN, SERVICE_TEST_SENSORS_NOTIFY, _handle_test_sensors)
    hass.services.async_register(DOMAIN, SERVICE_SEND_REPORT, _handle_send_report)
    hass.data[SERVICES_KEY] = True


async def async_unregister_services(hass: HomeAssistant) -> None:
    if hass.data.get(RUNTIME_KEY) and hass.data[RUNTIME_KEY]:
        return
    for service_name in (SERVICE_TEST_SWITCHES_NOTIFY, SERVICE_TEST_SENSORS_NOTIFY, SERVICE_SEND_REPORT):
        if hass.services.has_service(DOMAIN, service_name):
            hass.services.async_remove(DOMAIN, service_name)
    hass.data[SERVICES_KEY] = False
