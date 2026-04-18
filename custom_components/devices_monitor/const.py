from __future__ import annotations

DOMAIN = "devices_monitor"
PLATFORMS: list[str] = []

CONF_MODE = "mode"
CONF_INTERVAL = "interval"

CONF_SWITCHES_LIST = "switches_list"
CONF_SWITCHES_NOTIFY_ON = "switches_notify_on"
CONF_SWITCHES_NOTIFY_OFF = "switches_notify_off"
CONF_SWITCHES_NOTIFY_REPORT = "switches_notify_report"
CONF_SWITCHES_REPORT_SCHEDULE = "switches_report_schedule"
CONF_SWITCHES_NOTIFY_COOLDOWN = "switches_notify_cooldown"

CONF_SENSORS_BINARY = "sensors_binary"
CONF_SENSORS_THRESHOLDS = "sensors_thresholds"
CONF_SENSORS_NOTIFY_ON = "sensors_notify_on"
CONF_SENSORS_NOTIFY_OFF = "sensors_notify_off"
CONF_SENSORS_NOTIFY_ALERTS = "sensors_notify_alerts"
CONF_SENSORS_NOTIFY_TTS = "sensors_notify_tts"
CONF_SENSORS_REPORT_SCHEDULE = "sensors_report_schedule"
CONF_SENSORS_NOTIFY_COOLDOWN = "sensors_notify_cooldown"
CONF_THRESHOLDS_NOTIFY_COOLDOWN = "thresholds_notify_cooldown"

CONF_NOTIFICATION_TITLE = "notification_title"
CONF_REPORT_TITLE = "report_title"
CONF_TELEGRAM_CHAT_ID = "telegram_chat_id"

CONF_SWITCH_ON_TEMPLATE = "switch_on_template"
CONF_SWITCH_OFF_TEMPLATE = "switch_off_template"
CONF_SENSOR_ON_TEMPLATE = "sensor_on_template"
CONF_SENSOR_OFF_TEMPLATE = "sensor_off_template"
CONF_SENSOR_ALERT_TEMPLATE = "sensor_alert_template"
CONF_THRESHOLD_HIGH_TEMPLATE = "threshold_high_template"
CONF_THRESHOLD_RECOVERY_TEMPLATE = "threshold_recovery_template"

DEFAULT_MODE = "both"
DEFAULT_INTERVAL = 10
DEFAULT_NOTIFICATION_TITLE = "Монитор устройств"
DEFAULT_REPORT_TITLE = "Отчёт мониторинга"
DEFAULT_SWITCH_ON_TEMPLATE = "{name}: включено"
DEFAULT_SWITCH_OFF_TEMPLATE = "{name}: выключено"
DEFAULT_SENSOR_ON_TEMPLATE = "{name}: активен"
DEFAULT_SENSOR_OFF_TEMPLATE = "{name}: неактивен"
DEFAULT_SENSOR_ALERT_TEMPLATE = "Тревога: {name} = {new_state}"
DEFAULT_THRESHOLD_HIGH_TEMPLATE = "{name}: {value}{unit} >= {threshold}"
DEFAULT_THRESHOLD_RECOVERY_TEMPLATE = "{name}: значение вернулось в норму ({value}{unit})"

SERVICE_TEST_SWITCHES_NOTIFY = "test_switches_notify"
SERVICE_TEST_SENSORS_NOTIFY = "test_sensors_notify"
SERVICE_SEND_REPORT = "send_report"

RUNTIME_KEY = f"{DOMAIN}_runtime"
SERVICES_KEY = f"{DOMAIN}_services_registered"
