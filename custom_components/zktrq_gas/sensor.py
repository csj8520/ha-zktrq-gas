"""周口天然气传感器: 表读数、余额、上一日/本月/本年用量与气费。"""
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

from .const import CONF_ACCOUNT, DOMAIN

# (data_key, 名称, unique_id 后缀, device_class, state_class, 单位, 显示精度)
SENSOR_TYPES = (
    ("meter_base", "燃气表读数", "meter", SensorDeviceClass.GAS, SensorStateClass.TOTAL_INCREASING, UnitOfVolume.CUBIC_METERS, 2),
    ("balance", "燃气表余额", "balance", SensorDeviceClass.MONETARY, None, "CNY", 2),
    ("daily_amount", "上一日用气量", "daily_amount", SensorDeviceClass.GAS, None, UnitOfVolume.CUBIC_METERS, 2),
    ("daily_fee", "上一日气费", "daily_fee", SensorDeviceClass.MONETARY, None, "CNY", 2),
    ("month_amount", "本月用气量", "month_amount", SensorDeviceClass.GAS, SensorStateClass.TOTAL_INCREASING, UnitOfVolume.CUBIC_METERS, 2),
    ("month_fee", "本月气费", "month_fee", SensorDeviceClass.MONETARY, SensorStateClass.TOTAL, "CNY", 2),
    ("year_amount", "本年累计用气量", "year_amount", SensorDeviceClass.GAS, SensorStateClass.TOTAL_INCREASING, UnitOfVolume.CUBIC_METERS, 2),
    ("year_fee", "本年累计气费", "year_fee", SensorDeviceClass.MONETARY, SensorStateClass.TOTAL, "CNY", 2),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    key = coordinator.data.get("meternumber") or entry.data[CONF_ACCOUNT]
    device = DeviceInfo(
        identifiers={(DOMAIN, key)},
        name="周口燃气表",
        manufacturer="周口天然气",
    )
    async_add_entities(
        [ZktrqGasSensor(coordinator, key, device, spec) for spec in SENSOR_TYPES]
    )


class ZktrqGasSensor(CoordinatorEntity, SensorEntity):
    """按 SENSOR_TYPES 定义生成的数据点传感器。"""

    def __init__(self, coordinator, key: str, device: DeviceInfo, spec: tuple) -> None:
        super().__init__(coordinator)
        data_key, name, suffix, device_class, state_class, unit, precision = spec
        self._data_key = data_key
        self._attr_unique_id = f"{DOMAIN}_{key}_{suffix}"
        self._attr_name = name
        self._attr_device_info = device
        self._attr_device_class = device_class
        self._attr_state_class = state_class
        self._attr_native_unit_of_measurement = unit
        self._attr_suggested_display_precision = precision

    @property
    def native_value(self):
        return self.coordinator.data.get(self._data_key)

    @property
    def extra_state_attributes(self):
        if self._data_key != "meter_base":
            return None
        data = self.coordinator.data
        return {
            "表号": data.get("meternumber"),
            "表型": data.get("brand"),
            "上报时间": data.get("report_time"),
        }
