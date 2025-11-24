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
    
    # Ensure the temporary directory exists
    temp_dir = hass.config.path("www", "hatelegramgraph_temp")
    if not os.path.exists(temp_dir):
        try:
            os.makedirs(temp_dir, exist_ok=True)
            _LOGGER.debug("Created temporary directory: %s", temp_dir)
        except Exception as e:
            _LOGGER.warning("Could not create temporary directory %s: %s", temp_dir, e)

    async def handle_send_graph(call: ServiceCall):
        """Handle the service call."""
        entity_ids = call.data.get("entity_id")
        if isinstance(entity_ids, str):
            entity_ids = [entity_ids]
            
        hours = call.data.get("hours", 24)
        title = call.data.get("title", "Graph")
        target = call.data.get("target")
        config_entry_id = call.data.get("config_entry_id")

        _LOGGER.debug("Service called for entities: %s, hours: %s, target: %s", entity_ids, hours, target)

        end_time = dt_util.now()
        start_time = end_time - timedelta(hours=hours)

        def get_history():
            # history.state_changes_during_period expects a single entity_id string or None
            # It does NOT support a list of entity_ids directly in older versions or specific implementations.
            # However, looking at the error "AttributeError: 'list' object has no attribute 'lower'",
            # it seems the function expects a single string if passed as the 4th argument.
            
            # We should use get_significant_states or similar if we want multiple, 
            # OR loop through them.
            # But actually, state_changes_during_period signature is:
            # (hass, start_time, end_time=None, entity_id=None, no_attributes=False, descending=False, limit=None, include_start_time_state=True)
            
            # If we pass a list to entity_id, it fails because it tries to .lower() it.
            # We need to fetch history for each entity separately or use a different function.
            
            # Let's fetch for each entity and merge the results.
            results = {}
            for eid in entity_ids:
                hist = history.state_changes_during_period(
                    hass,
                    start_time,
                    end_time,
                    eid,
                    include_start_time_state=True,
                    no_attributes=True
                )
                if hist and eid in hist:
                    results[eid] = hist[eid]
            return results

        history_data = await hass.async_add_executor_job(get_history)
        
        if not history_data:
            _LOGGER.warning("No history found for any entities")
            return

        # Prepare data for plotting
        data_to_plot = []
        
        for eid in entity_ids:
            if eid not in history_data:
                continue
                
            # Get unit and friendly name from current state
            state_obj = hass.states.get(eid)
            unit = state_obj.attributes.get("unit_of_measurement", "") if state_obj else ""
            name = state_obj.attributes.get("friendly_name", eid) if state_obj else eid
            
            entity_history = history_data[eid]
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
            
            if dates:
                data_to_plot.append({
                    'entity_id': eid,
                    'name': name,
                    'unit': unit,
                    'dates': dates,
                    'values': values
                })

        if not data_to_plot:
            _LOGGER.warning("No numeric data found for any entities")
            return

        _LOGGER.debug("Generating graph for %d entities", len(data_to_plot))

        def generate_plot():
            fig, ax1 = plt.subplots(figsize=(10, 6))
            
            # Group by unit
            by_unit = {}
            for item in data_to_plot:
                u = item['unit']
                if u not in by_unit:
                    by_unit[u] = []
                by_unit[u].append(item)
            
            units = list(by_unit.keys())
            
            # Setup axes
            axes = [ax1]
            if len(units) > 1:
                ax2 = ax1.twinx()
                axes.append(ax2)
            
            lines = []
            
            # Iterate through units
            for i, unit in enumerate(units):
                # If we have more than 2 units, map them to the second axis (index 1)
                ax_idx = 0 if i == 0 else 1
                current_ax = axes[ax_idx]
                
                current_ax.set_ylabel(unit)
                
                for item in by_unit[unit]:
                    vals = item['values']
                    if not vals: continue
                    
                    min_v = min(vals)
                    max_v = max(vals)
                    avg_v = sum(vals) / len(vals)
                    last_v = vals[-1]
                    
                    # Detailed legend
                    label = f"{item['name']}: {last_v:.1f}{unit} (Min:{min_v:.1f} Max:{max_v:.1f} Avg:{avg_v:.1f})"
                    
                    # Use dashed line for secondary axis to distinguish
                    linestyle = '-' if ax_idx == 0 else '--'
                    
                    l, = current_ax.plot(
                        item['dates'], 
                        vals, 
                        label=label, 
                        linestyle=linestyle, 
                        linewidth=2
                    )
                    lines.append(l)

            ax1.set_title(title)
            ax1.set_xlabel("Time")
            ax1.grid(True)
            ax1.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
            fig.autofmt_xdate()
            
            # Combined legend
            labels = [l.get_label() for l in lines]
            # Place legend below the plot
            ax1.legend(lines, labels, loc='upper center', bbox_to_anchor=(0.5, -0.15), fancybox=True, shadow=True, ncol=1)
            
            buf = io.BytesIO()
            plt.savefig(buf, format='png', bbox_inches='tight')
            plt.close(fig)
            buf.seek(0)
            return buf

        img_buf = await hass.async_add_executor_job(generate_plot)

        def save_temp_file(buffer):
            # Use Home Assistant's config directory to store the temp file
            # This ensures it's in a path that is generally accessible or can be allowlisted
            # However, for telegram_bot, we need to be careful.
            # A better approach for telegram_bot integration is to pass the file content directly if possible,
            # but send_photo expects a file path or URL.
            # The error "File path has not been configured in allowlist_external_dirs" means
            # we are saving to /tmp which is not allowed by default.
            
            # Let's try to save it in the config directory under a 'www' subfolder if it exists,
            # or just use the 'share' folder if available, or the config folder itself.
            # But the safest way that doesn't require user config changes is to use the 'www' folder
            # which is exposed as /local/, but telegram_bot reads local files from disk.
            
            # Actually, the best way is to use the 'hass.config.path' to save it within the config folder
            # because /tmp is definitely blocked.
            
            # Let's create a temporary directory inside the config folder
            temp_dir = hass.config.path("www", "hatelegramgraph_temp")
            if not os.path.exists(temp_dir):
                os.makedirs(temp_dir, exist_ok=True)
                
            fd, path = tempfile.mkstemp(suffix=".png", dir=temp_dir)
            with os.fdopen(fd, 'wb') as tmp:
                tmp.write(buffer.getvalue())
            return path

        temp_path = await hass.async_add_executor_job(save_temp_file, img_buf)
        _LOGGER.debug("Graph saved to temporary file: %s", temp_path)

        try:
            telegram_data = {
                "file": temp_path,
                "caption": title
            }
            if target:
                telegram_data["target"] = target
            if config_entry_id:
                telegram_data["config_entry_id"] = config_entry_id
            
            _LOGGER.debug("Sending graph to telegram_bot service")
            await hass.services.async_call("telegram_bot", "send_photo", telegram_data)
            _LOGGER.debug("Graph sent successfully")
        except Exception as e:
            _LOGGER.error("Error sending graph to telegram: %s", e)
        finally:
            await hass.async_add_executor_job(os.remove, temp_path)

    hass.services.async_register(DOMAIN, SERVICE_SEND_GRAPH, handle_send_graph)

    return True
