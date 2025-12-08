"""Sensor platform for Overgaz integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import GasUsageData
from .const import DOMAIN
from .coordinator import OvergazCoordinator


@dataclass(frozen=True, kw_only=True)
class OvergazSensorEntityDescription(SensorEntityDescription):
    """Describes Overgaz sensor entity."""

    value_fn: Callable[[GasUsageData], float | None]
    extra_attrs_fn: Callable[[GasUsageData], dict[str, Any]] | None = None


SENSOR_TYPES: tuple[OvergazSensorEntityDescription, ...] = (
    OvergazSensorEntityDescription(
        key="last_month",
        name="Gas Last Month",
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        device_class=SensorDeviceClass.GAS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=3,
        value_fn=lambda data: data.current_month_usage,
        extra_attrs_fn=lambda data: {
            "period_name": data.current_month_name,
            "year": data.current_year,
            "month": data.current_month,
        },
    ),
    OvergazSensorEntityDescription(
        key="yearly_total",
        name="Gas This Year",
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        device_class=SensorDeviceClass.GAS,
        state_class=SensorStateClass.TOTAL,
        suggested_display_precision=3,
        value_fn=lambda data: data.yearly_total,
        extra_attrs_fn=lambda data: {
            "year": data.current_year,
            "months_included": data.months_in_yearly_total,
        },
    ),
    OvergazSensorEntityDescription(
        key="total_consumption",
        name="Gas Meter Total",
        native_unit_of_measurement=UnitOfVolume.CUBIC_METERS,
        device_class=SensorDeviceClass.GAS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=3,
        value_fn=lambda data: data.cumulative_total,
        extra_attrs_fn=lambda data: {
            "months_included": data.cumulative_months,
        },
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Overgaz sensors based on a config entry."""
    coordinator: OvergazCoordinator = hass.data[DOMAIN][entry.entry_id]

    async_add_entities(
        OvergazSensor(coordinator, description, entry)
        for description in SENSOR_TYPES
    )


class OvergazSensor(CoordinatorEntity[OvergazCoordinator], SensorEntity):
    """Representation of an Overgaz sensor."""

    entity_description: OvergazSensorEntityDescription

    def __init__(
        self,
        coordinator: OvergazCoordinator,
        description: OvergazSensorEntityDescription,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        # Use explicit name instead of has_entity_name to avoid device class override
        self._attr_name = f"Overgaz {description.name}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Overgaz Gas Meter",
            manufacturer="Overgaz",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> float | None:
        """Return the state of the sensor."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return extra state attributes."""
        if self.coordinator.data is None or self.entity_description.extra_attrs_fn is None:
            return None
        return self.entity_description.extra_attrs_fn(self.coordinator.data)
