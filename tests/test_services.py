"""Fork-only experimental control box raw-write action."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from salus_it600.exceptions import IT600CommandError, IT600DeviceNotFoundError, IT600ValidationError

from custom_components.salus import services
from custom_components.salus.const import DOMAIN

DATA = {"device_id": "001e5e0902c5be47", "section": "sCtrBox", "property": "SetMasterMode", "value": 4}


def _entry(write, state=ConfigEntryState.LOADED):
    coordinator = SimpleNamespace(gateway_lock=asyncio.Lock(), async_request_refresh=AsyncMock())
    gateway = SimpleNamespace(write_control_box_property=write)
    return SimpleNamespace(state=state, runtime_data=SimpleNamespace(coordinator=coordinator, gateway=gateway))


def _call(*entries):
    hass = SimpleNamespace(config_entries=SimpleNamespace(async_entries=Mock(return_value=list(entries))))
    return SimpleNamespace(hass=hass, data=DATA)


def test_registered_for_administrators_only():
    hass = object()
    with patch.object(services, "async_register_admin_service") as register:
        services.async_setup_services(hass)
    register.assert_called_once()
    assert register.call_args.args[:3] == (hass, DOMAIN, services.SERVICE_WRITE_CONTROL_BOX_PROPERTY)


async def test_writes_through_the_gateway_that_has_the_box():
    other = _entry(AsyncMock(side_effect=IT600DeviceNotFoundError("no box")))
    unloaded = _entry(AsyncMock(), state=ConfigEntryState.NOT_LOADED)
    owner = _entry(AsyncMock())
    await services._async_write_control_box_property(_call(other, unloaded, owner))
    owner.runtime_data.gateway.write_control_box_property.assert_awaited_once_with(
        "001e5e0902c5be47", "sCtrBox", "SetMasterMode", 4
    )
    unloaded.runtime_data.gateway.write_control_box_property.assert_not_called()
    owner.runtime_data.coordinator.async_request_refresh.assert_awaited_once()


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (IT600ValidationError("prop must be a Set* write field"), ServiceValidationError),
        (IT600CommandError("rejected"), HomeAssistantError),
        (TimeoutError(), HomeAssistantError),
    ],
)
async def test_errors_are_mapped(error, expected):
    with pytest.raises(expected):
        await services._async_write_control_box_property(_call(_entry(AsyncMock(side_effect=error))))


async def test_unknown_box():
    with pytest.raises(ServiceValidationError, match="No control box"):
        await services._async_write_control_box_property(
            _call(_entry(AsyncMock(side_effect=IT600DeviceNotFoundError("no box"))))
        )
