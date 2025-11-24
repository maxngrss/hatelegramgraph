import logging
import io
import os
import tempfile
from datetime import timedelta
import voluptuous as vol

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util
from homeassistant.components.recorder import history
import homeassistant.helpers.config_validation as cv

_LOGGER = logging.getLogger(__name__)

DOMAIN = "hatelegramgraph"
SERVICE_SEND_GRAPH = "send_graph"

async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the component."""

    async def handle_send_graph(call: ServiceCall):
        """Handle the service call."""
        entity_id = call.data.get("entity_id")
        hours = call.data.get("hours", 24)
        title = call.data.get("title", f"History for {entity_id}")
        target = call.data.get("target")

        end_time = dt_util.now()
        start_time = end_time - timedelta(hours=hours)

        def get_history():
            return history.state_changes_during_period(
                hass,
                start_time,
                end_time,
                entity_id,
                include_start_time_state=True,
                no_attributes=True
            )

        history_data = await hass.async_add_executor_job(get_history)
        
        if not history_data or entity_id not in history_data:
            _LOGGER.warning("No history found for %s", entity_id)
            return

        entity_history = history_data[entity_id]
        
        dates = []
        values = []
        
        for state in entity_history:
            try:
                if state.state in ['unknown', 'unavailable']:
                    continue
                val = float(state.state)
                dates.append(state.last_updated)
                values.append(val)
            except ValueError:
                continue

        if not dates:
            _LOGGER.warning("No numeric data found for %s", entity_id)
            return

        def generate_plot():
            fig, ax = plt.subplots(figsize=(10, 6))
            ax.plot(dates, values, marker='o', linestyle='-', markersize=2)
            ax.set_title(title)
            ax.set_xlabel("Time")
            ax.set_ylabel("Value")
            ax.grid(True)
            
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
            fig.autofmt_xdate()

            buf = io.BytesIO()
            plt.savefig(buf, format='png')
            plt.close(fig)
            buf.seek(0)
            return buf

        img_buf = await hass.async_add_executor_job(generate_plot)

        def save_temp_file(buffer):
            fd, path = tempfile.mkstemp(suffix=".png")
            with os.fdopen(fd, 'wb') as tmp:
                tmp.write(buffer.getvalue())
            return path

        temp_path = await hass.async_add_executor_job(save_temp_file, img_buf)

        try:
            telegram_data = {
                "file": temp_path,
                "caption": title
            }
            if target:
                telegram_data["target"] = target
                
            await hass.services.async_call("telegram_bot", "send_photo", telegram_data)
        except Exception as e:
            _LOGGER.error("Error sending graph to telegram: %s", e)
        finally:
            await hass.async_add_executor_job(os.remove, temp_path)

    hass.services.async_register(DOMAIN, SERVICE_SEND_GRAPH, handle_send_graph)

    return True
