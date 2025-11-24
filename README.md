# HA Telegram Graph

A Home Assistant custom component to generate graphs of entity history and send them via Telegram.

## Installation

### Option 1: HACS (Recommended)

1. Go to HACS > Integrations > 3 dots (top right) > Custom repositories.
2. Add the URL of this repository.
3. Select "Integration" as the category.
4. Click "Add" and then install the integration.
5. Add `hatelegramgraph:` to your `configuration.yaml` file.
6. Restart Home Assistant.

### Option 2: Manual

1. Copy the `custom_components/hatelegramgraph` directory to your Home Assistant `config/custom_components/` directory.
2. Add `hatelegramgraph:` to your `configuration.yaml` file.
3. Restart Home Assistant.

## Configuration

Ensure you have the `telegram_bot` integration configured in your Home Assistant.

```yaml
# Example configuration.yaml
telegram_bot:
  - platform: polling
    api_key: "YOUR_API_KEY"
    allowed_chat_ids:
      - 123456789

hatelegramgraph:
```

## Usage

You can use the `hatelegramgraph.send_graph` service in your automations or scripts.

### Service: `hatelegramgraph.send_graph`

| Field | Description | Required | Default |
| --- | --- | --- | --- |
| `entity_id` | The entity ID to graph (e.g., `sensor.temperature`). | Yes | - |
| `hours` | Number of hours of history to include. | No | 24 |
| `title` | Title of the graph. | No | "History for {entity_id}" |
| `target` | Telegram chat ID to send to. | No | Default configured in telegram_bot |

### Example Automation

```yaml
automation:
  - alias: "Send Daily Temperature Graph"
    trigger:
      - platform: time
        at: "08:00:00"
    action:
      - service: hatelegramgraph.send_graph
        data:
          entity_id: sensor.living_room_temperature
          hours: 24
          title: "Living Room Temperature (Last 24h)"
```
