"""周口天然气传感器: 表读数、余额、用量气费、数据更新时间。"""
from __future__ import annotations

from datetime import datetime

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
from homeassistant.util import dt as dt_util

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
    ("report_time", "数据更新时间", "report_time", SensorDeviceClass.TIMESTAMP, None, None, None),
)


def _parse_upstream_time(value: str) -> datetime | None:
    """把上游 'YYYY-M-D HH:MM:SS' 文本解析为带本地时区的时间。"""
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(
            tzinfo=dt_util.DEFAULT_TIME_ZONE
        )
    except (TypeError, ValueError):
        return None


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
        raw = self.coordinator.data.get(self._data_key)
        if raw is not None and self._attr_device_class == SensorDeviceClass.TIMESTAMP:
            return _parse_upstream_time(raw)
        return raw

    @property
    def extra_state_attributes(self):
        if self._data_key != "meter_base":
            return None
        data = self.coordinator.data
        return {
            "表号": data.get("meternumber"),
            "表型": data.get("brand"),
        }
