"""周口天然气传感器: 表读数 + 表上余额。"""
from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfVolume
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_USERINFO_ID, DOMAIN


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    userinfo_id = entry.data[CONF_USERINFO_ID]
    device = DeviceInfo(
        identifiers={(DOMAIN, userinfo_id)},
        name="周口燃气表",
        manufacturer="周口天然气",
    )
    async_add_entities(
        [
            ZktrqGasMeterSensor(coordinator, userinfo_id, device),
            ZktrqGasBalanceSensor(coordinator, userinfo_id, device),
        ]
    )


class ZktrqGasMeterSensor(CoordinatorEntity, SensorEntity):
    """表读数 (m³), total_increasing, 可直接接入能源面板燃气来源。"""

    _attr_device_class = SensorDeviceClass.GAS
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfVolume.CUBIC_METERS
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator, userinfo_id: str, device: DeviceInfo) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{DOMAIN}_{userinfo_id}_meter"
        self._attr_name = "燃气表读数"
        self._attr_device_info = device

    @property
    def native_value(self):
        return self.coordinator.data["meter_base"]

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data
        return {
            "日用量": data.get("daily_amount"),
            "日费用": data.get("daily_fee"),
            "上报时间": data.get("report_time"),
            "表号": data.get("meternumber"),
            "表型": data.get("brand"),
        }


class ZktrqGasBalanceSensor(CoordinatorEntity, SensorEntity):
    """表上余额 (预付费金额)。"""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = "CNY"
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator, userinfo_id: str, device: DeviceInfo) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{DOMAIN}_{userinfo_id}_balance"
        self._attr_name = "燃气表余额"
        self._attr_device_info = device

    @property
    def native_value(self):
        return self.coordinator.data["balance"]
