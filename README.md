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

### 1. Telegram Bot
Ensure you have the `telegram_bot` integration configured via the Home Assistant UI (Settings > Devices & Services).
*Note: YAML configuration for Telegram Bot is deprecated.*

### 2. Create Directory & Allowlist (Required)

Home Assistant requires you to explicitly allow access to directories for sending files, and **the directory must exist** before you restart.

1.  **Create the folder**:
    Run this command in your Home Assistant terminal (or create the folder using File Editor/VS Code):
    ```bash
    mkdir -p /config/www/hatelegramgraph_temp
    ```

2.  **Update `configuration.yaml`**:
    Add the path to the allowlist:
    ```yaml
    homeassistant:
      allowlist_external_dirs:
        - "/config/www/hatelegramgraph_temp"
    ```

### 3. Component Configuration
Add the component to your configuration:

```yaml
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
| `config_entry_id` | Config Entry ID of the bot to use (if multiple bots). | No | - |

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
          entity_id: 
            - sensor.living_room_temperature
            - sensor.living_room_humidity
          hours: 24
          title: "Living Room Climate"
          # Optional: Specify which bot to use if you have multiple
          # config_entry_id: "01KATYCX4DHWD6Y9BW2K4034QR"
```
