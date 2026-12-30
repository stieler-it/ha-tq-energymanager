"""Platform for TQ Energy Manager sensors."""

from typing import override

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    CONF_MODEL,
    CONF_TOKEN,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from tqenergymanager import (
    TQDATA_ACTIVE_ENERGY_FEEDIN,
    TQDATA_ACTIVE_ENERGY_PURCHASE,
    TQDATA_ACTIVE_POWER_FEEDIN,
    TQDATA_ACTIVE_POWER_PURCHASE,
    TQDATA_SUPPLY_FREQUENCY,
)

from .const import CONF_SERIALNUMBER, DOMAIN, MODEL_EM300, MODEL_EM420
from .coordinator import TqEnergyManagerConfigEntry, TqEnergyManagerCoordinator

PARALLEL_UPDATES = 0

SENSOR_TYPES: tuple[SensorEntityDescription, ...] = (
    SensorEntityDescription(
        key=TQDATA_ACTIVE_POWER_PURCHASE,
        translation_key=TQDATA_ACTIVE_POWER_PURCHASE,
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key=TQDATA_ACTIVE_ENERGY_PURCHASE,
        translation_key=TQDATA_ACTIVE_ENERGY_PURCHASE,
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    SensorEntityDescription(
        key=TQDATA_ACTIVE_POWER_FEEDIN,
        translation_key=TQDATA_ACTIVE_POWER_FEEDIN,
        device_class=SensorDeviceClass.POWER,
        native_unit_of_measurement=UnitOfPower.WATT,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    SensorEntityDescription(
        key=TQDATA_ACTIVE_ENERGY_FEEDIN,
        translation_key=TQDATA_ACTIVE_ENERGY_FEEDIN,
        device_class=SensorDeviceClass.ENERGY,
        native_unit_of_measurement=UnitOfEnergy.WATT_HOUR,
        state_class=SensorStateClass.TOTAL_INCREASING,
    ),
    SensorEntityDescription(
        key=TQDATA_SUPPLY_FREQUENCY,
        translation_key=TQDATA_SUPPLY_FREQUENCY,
        device_class=SensorDeviceClass.FREQUENCY,
        native_unit_of_measurement=UnitOfFrequency.HERTZ,
        suggested_display_precision=3,
        state_class=SensorStateClass.MEASUREMENT,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TqEnergyManagerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensor platform."""
    coordinator = entry.runtime_data
    # Entries created before version 0.4.0 have no model.
    model = entry.data.get(
        CONF_MODEL, MODEL_EM420 if CONF_TOKEN in entry.data else MODEL_EM300
    )
    # An EM100 does not measure feed-in.
    async_add_entities(
        EnergyMeterSensor(
            coordinator, description, entry.data[CONF_SERIALNUMBER], model
        )
        for description in SENSOR_TYPES
        if description.key in coordinator.data
    )


class EnergyMeterSensor(CoordinatorEntity[TqEnergyManagerCoordinator], SensorEntity):
    """Representation of a Energy Manager data Sensor."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: TqEnergyManagerCoordinator,
        description: SensorEntityDescription,
        device_serial: str,
        model: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{device_serial}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_serial)},
            manufacturer="TQ-Automation",
            model=model,
            name=model,
            serial_number=device_serial,
        )

    @property
    @override
    def native_value(self) -> StateType:
        """Return the state of the sensor."""
        return self.coordinator.data.get(self.entity_description.key)
