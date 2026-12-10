"""Fork-only actions: the experimental raw write to an Altech ALTHRCU800 control box."""

from __future__ import annotations

import asyncio

try:
    import probatio as vol
except ImportError:  # Home Assistant before 2026.12
    import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service
from salus_it600.exceptions import IT600DeviceNotFoundError, IT600Error

from .const import DOMAIN, GATEWAY_COMMAND_TIMEOUT_SECONDS

SERVICE_WRITE_CONTROL_BOX_PROPERTY = "write_control_box_property"
WRITE_CONTROL_BOX_SCHEMA = vol.Schema(
    {
        vol.Required("device_id"): cv.string,
        vol.Required("section"): vol.In(["sCtrBox", "sIntCtr", "sComm"]),
        vol.Required("property"): cv.string,
        vol.Required("value"): vol.Any(vol.Coerce(int), cv.string),
    }
)


def async_setup_services(hass: HomeAssistant) -> None:
    """Register the integration's actions, once, for administrators only."""
    async_register_admin_service(
        hass,
        DOMAIN,
        SERVICE_WRITE_CONTROL_BOX_PROPERTY,
        _async_write_control_box_property,
        schema=WRITE_CONTROL_BOX_SCHEMA,
    )


async def _async_write_control_box_property(call: ServiceCall) -> None:
    """Experimental: write one Set* property of an ALTHRCU800 control box."""
    device_id = call.data["device_id"]
    entries = [
        entry
        for entry in call.hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    ]
    for entry in entries:
        runtime = entry.runtime_data
        try:
            async with runtime.coordinator.gateway_lock:
                async with asyncio.timeout(GATEWAY_COMMAND_TIMEOUT_SECONDS):
                    await runtime.gateway.write_control_box_property(
                        device_id, call.data["section"], call.data["property"], call.data["value"]
                    )
        except IT600DeviceNotFoundError:
            continue  # Another gateway's box.
        except ValueError as err:  # IT600ValidationError
            raise ServiceValidationError(f"Invalid control box write: {err}") from err
        except TimeoutError as err:
            raise HomeAssistantError("Control box write failed: the gateway did not respond in time") from err
        except IT600Error as err:
            raise HomeAssistantError(f"Control box write failed: {err}") from err
        await runtime.coordinator.async_request_refresh()
        return
    raise ServiceValidationError(f"No control box with UniID {device_id} found")
