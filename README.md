# Монитор устройств

![Devices Monitor](assets/logo.png)

Кастомная интеграция для **Home Assistant**, которая следит за состоянием устройств и отправляет уведомления при изменениях, тревогах и превышении заданных порогов.

![Icon](assets/icon.png)

## Возможности

- мониторинг `switch` и `light`
- мониторинг `binary_sensor`
- уведомления при **изменении состояния**
- резервный **опрос устройств** с интервалом от **1 до 120 минут**
- контроль **числовых порогов** для сенсоров
- отдельные **cooldown** для разных типов уведомлений
- настраиваемые **шаблоны сообщений**
- сервис отправки **отчёта**
- поддержка **TTS-уведомлений**
- настройка полностью через **UI Home Assistant**

## Для чего подходит

Интеграция удобна, когда нужно:
- следить за включением и выключением света, реле и розеток
- получать уведомления о срабатывании датчиков дыма, движения, открытия, протечки
- контролировать температуру, влажность, напряжение и другие числовые значения по порогам
- отправлять периодические или ручные отчёты по состоянию устройств

## Установка

### Вариант 1. Вручную

1. Скопируй папку `custom_components/devices_monitor` в:
   ```
   /config/custom_components/devices_monitor
   ```
2. Перезапусти Home Assistant.
3. Перейди в **Настройки → Устройства и службы → Добавить интеграцию**.
4. Найди **Мониторинг устройств**.

### Вариант 2. Через GitHub

1. Загрузи содержимое этого архива в репозиторий GitHub.
2. Создай релиз `v1.3.3`.
3. При необходимости подключи репозиторий в HACS как кастомный.

## Структура репозитория

```text
custom_components/devices_monitor/
blueprints/automation/devices_monitor/
assets/logo.png
assets/icon.png
README.md
CHANGELOG.md
hacs.json
```

## Настройки интеграции

### Основные
- **interval** — резервный интервал опроса, от 1 до 120 минут
- **switches_list** — список `switch` и `light`
- **sensors_binary** — список `binary_sensor`
- **sensors_thresholds** — JSON с порогами для числовых сенсоров

Пример `sensors_thresholds`:

```json
{
  "sensor.temperature_kitchen": 30,
  "sensor.humidity_bathroom": 70
}
```

### Notify-сервисы
В поля уведомлений указываются сервисы в формате:

```text
notify.telegram
notify.mobile_app_phone
```

Можно указывать несколько сервисов, каждый с новой строки.

### Cooldown
- `switches_notify_cooldown`
- `sensors_notify_cooldown`
- `thresholds_notify_cooldown`

Это защита от дублей и спама уведомлениями.

### Шаблоны сообщений
Поддерживаются переменные:
- `{name}`
- `{friendly_name}`
- `{entity_id}`
- `{state}`
- `{old_state}`
- `{new_state}`
- `{value}`
- `{threshold}`
- `{unit}`

Примеры:

```text
{name}: включено
```

```text
Тревога: {friendly_name} = {new_state}
```

```text
{name}: {value}{unit} >= {threshold}
```

## Сервисы

### `devices_monitor.test_switches_notify`
Тест уведомлений для выключателей и света.

### `devices_monitor.test_sensors_notify`
Тест уведомлений для сенсоров.

### `devices_monitor.send_report`
Отправка сводного отчёта по объектам, добавленным в интеграцию.

## Логика работы

- при изменении состояния `switch`/`light` уведомление отправляется сразу
- при изменении состояния `binary_sensor` уведомление отправляется сразу
- при превышении числового порога отправляется тревожное сообщение
- при возврате значения ниже порога отправляется сообщение о нормализации
- резервный интервальный опрос нужен на случай, если событие состояния было пропущено

## Blueprint

В архив включён blueprint:

```text
blueprints/automation/devices_monitor/report_sensors.yaml
```

## Файлы брендинга

- `assets/logo.png` — баннер для GitHub README
- `assets/icon.png` — иконка для README и релиза
- `custom_components/devices_monitor/icon.png` — иконка внутри интеграции

## Рекомендуемое описание репозитория

Home Assistant custom integration for monitoring switches, lights, binary sensors, thresholds and notifications.

## Рекомендуемые topics

```text
home-assistant
homeassistant
hacs
custom-component
notifications
monitoring
sensors
binary-sensor
switch
```

## Примечание

Если после обновления в Home Assistant осталась старая запись интеграции и она ведёт себя странно, проще всего удалить интеграцию и добавить заново. Home Assistant иногда держится за старый кэш так, будто это семейная реликвия.


## Telegram

Интеграция поддерживает как обычные сервисы `notify.*`, так и `telegram_bot.send_message`.

Если используется `telegram_bot.send_message`, укажи в параметрах интеграции поле `telegram_chat_id` — один chat id или несколько через запятую.
