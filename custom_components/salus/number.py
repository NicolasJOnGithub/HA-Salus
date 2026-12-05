"""Support for Salus number entities: Altech control box zone damper angles."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import DEGREE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import SalusConfigEntry, SalusDataUpdateCoordinator
from .entity import SalusEntity, async_setup_salus_platform_entities

PARALLEL_UPDATES = 1

DAMPER_SENSOR_SUFFIXES = ("_damper_min", "_damper_max")


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: SalusConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Salus number entities from a config entry."""
    # One setter per zone damper min / max sensor reported by the control box.
    async_setup_salus_platform_entities(
        config_entry,
        async_add_entities,
        SalusDamperAngleNumber,
        lambda data: {
            sensor_id: sensor
            for sensor_id, sensor in data.sensor_devices.items()
            if sensor_id.endswith(DAMPER_SENSOR_SUFFIXES)
        },
    )


class SalusDamperAngleNumber(SalusEntity, NumberEntity):
    """Minimum or maximum opening angle of an Altech control box zone damper."""

    _attr_entity_category = EntityCategory.CONFIG
    # Changes the airflow of the installation: enable it on purpose.
    _attr_entity_registry_enabled_default = False
    _attr_native_min_value = 0
    _attr_native_max_value = 90
    _attr_native_step = 1
    _attr_native_unit_of_measurement = DEGREE
    _attr_mode = NumberMode.BOX
    _attr_icon = "mdi:valve"
    _data_collection = "sensor_devices"

    def __init__(self, coordinator: SalusDataUpdateCoordinator, device_id: str) -> None:
        """Initialize the damper angle setter from its damper sensor."""
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"{device_id}_setting"
        self._set_child_entity_name_metadata(self._device)
        base = getattr(self, "_attr_name", None) or device_id
        self._attr_translation_key = None
        self._attr_name = f"{base} setting"

    @property
    def native_value(self) -> float | None:
        """Return the angle reported by the damper sensor."""
        value = self._pending_or_reported("native_value", self._device_attr("state"))
        return None if value is None else float(value)

    async def async_set_native_value(self, value: float) -> None:
        """Write the new angle to the zone damper."""
        angle = round(value)
        await self._async_run_pending_gateway_command(
            "set damper angle",
            lambda: self.coordinator.gateway.set_control_box_zone_damper(self._device_id, angle),
            {"native_value": angle},
        )
