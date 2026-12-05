"""Altech control box zone damper angle setters."""

from __future__ import annotations

import pytest
from homeassistant.const import EntityCategory
from homeassistant.exceptions import ServiceValidationError

from custom_components.salus.const import DOMAIN
from custom_components.salus.coordinator import SalusData
from custom_components.salus.number import SalusDamperAngleNumber
from tests.conftest import FakeCoordinator, make_sensor_device

BOX = "001e5e0902c5be47"
DAMPER_MAX = f"{BOX}_zone2_damper_max"


def _coordinator():
    box = make_sensor_device(
        BOX, "ALTHCU800 Control Box 1", model="ALTHRCU800", state=0, unit_of_measurement=None,
        device_class=None, data={"UniID": BOX, "Endpoint": 1},
    )
    damper = make_sensor_device(
        DAMPER_MAX, "ALTHCU800 Control Box 1 Cuisine damper max", model="ALTHRCU800", state=90,
        unit_of_measurement="°", device_class=None, parent_unique_id=BOX,
        entity_category="diagnostic", data={"UniID": BOX, "Endpoint": 2},
    )
    data = SalusData(
        climate_devices={},
        binary_sensor_devices={},
        switch_devices={},
        cover_devices={},
        sensor_devices={BOX: box, DAMPER_MAX: damper},
    )
    return FakeCoordinator(data=data)


def test_entity_attributes():
    entity = SalusDamperAngleNumber(_coordinator(), DAMPER_MAX)
    assert entity.unique_id == f"{DAMPER_MAX}_setting"
    assert entity.name == "Cuisine damper max setting"
    assert entity.entity_category == EntityCategory.CONFIG
    assert entity.entity_registry_enabled_default is False
    assert (entity.native_min_value, entity.native_max_value, entity.native_unit_of_measurement) == (0, 90, "°")
    assert entity.native_value == 90
    assert entity.device_info["identifiers"] == {(DOMAIN, BOX)}


async def test_set_value():
    coord = _coordinator()
    entity = SalusDamperAngleNumber(coord, DAMPER_MAX)
    await entity.async_set_native_value(60.0)
    assert ("set_control_box_zone_damper", DAMPER_MAX, 60) in coord.gateway.calls
    assert entity.native_value == 60
    assert coord.refresh_requests == 1


async def test_rejected_value_reverts():
    coord = _coordinator()
    coord.gateway.command_error = ValueError("The maximum angle cannot be below the minimum (5°)")
    entity = SalusDamperAngleNumber(coord, DAMPER_MAX)
    with pytest.raises(ServiceValidationError, match="minimum"):
        await entity.async_set_native_value(2)
    assert entity.native_value == 90
