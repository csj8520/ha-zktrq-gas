"""周口天然气: 物联网燃气表数据接入 Home Assistant。"""
from __future__ import annotations

import asyncio
import logging
from datetime import date, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .api import ZktrqGasApi, ZktrqGasError
from .const import (
    CATCH_UP_RETRY_MINUTES,
    CATCH_UP_RETRY_TOTAL,
    CONF_ACCOUNT,
    CONF_CATCH_UP,
    CONF_CATCH_UP_DELAY_MINUTES,
    CONF_UPDATE_INTERVAL_HOURS,
    DEFAULT_CATCH_UP,
    DEFAULT_CATCH_UP_DELAY_MINUTES,
    DEFAULT_UPDATE_INTERVAL_HOURS,
    DOMAIN,
)

PLATFORMS = [Platform.SENSOR]
_LOGGER = logging.getLogger(__name__)


def _report_is_today(report_time: str | None) -> bool:
    """上游最新一条记录是否已经是今天的。"""
    if not report_time:
        return False
    parts = str(report_time).split(" ")[0].split("-")
    if len(parts) != 3:
        return False
    try:
        return date(int(parts[0]), int(parts[1]), int(parts[2])) == date.today()
    except ValueError:
        return False


def _async_setup_catch_up(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coordinator: DataUpdateCoordinator,
    delay_minutes: int,
) -> None:
    """上报后自动补拉: 按最近上报时刻中位数定时, 未取到数据自动重试。"""
    cancel_daily = None
    scheduled_hm: tuple[int, int] | None = None
    retry_task: asyncio.Task | None = None

    @callback
    def _async_schedule_daily() -> None:
        """按最新数据计算每日补拉时间 (上报时刻中位数 + 延时), 变化时重排。"""
        nonlocal cancel_daily, scheduled_hm
        median = (coordinator.data or {}).get("report_median_time")
        if not median:
            return
        hour, minute = (int(part) for part in median.split(":"))
        hour, minute = divmod((hour * 60 + minute + delay_minutes) % 1440, 60)
        if (hour, minute) == scheduled_hm:
            return
        if cancel_daily is not None:
            cancel_daily()
        cancel_daily = async_track_time_change(
            hass, _async_catch_up, hour=hour, minute=minute, second=0
        )
        scheduled_hm = (hour, minute)
        _LOGGER.debug("catch-up scheduled daily at %02d:%02d", hour, minute)

    async def _async_catch_up(_now) -> None:
        """每日补拉: 已是今天的数据就跳过, 否则刷新, 仍未到就进入重试。"""
        nonlocal retry_task
        if _report_is_today((coordinator.data or {}).get("report_time")):
            return
        await coordinator.async_refresh()
        if _report_is_today((coordinator.data or {}).get("report_time")):
            return
        if retry_task is None or retry_task.done():
            _LOGGER.info(
                "catch-up: no fresh data yet, retrying every %d minutes up to %d times",
                CATCH_UP_RETRY_MINUTES,
                CATCH_UP_RETRY_TOTAL,
            )
            retry_task = entry.async_create_background_task(
                hass, _async_retry_until_today(), f"{DOMAIN}_catch_up_retry"
            )

    async def _async_retry_until_today() -> None:
        """数据未到就每隔一段时间重试, 拿到今天的新数据即停。"""
        for _ in range(CATCH_UP_RETRY_TOTAL):
            await asyncio.sleep(CATCH_UP_RETRY_MINUTES * 60)
            await coordinator.async_refresh()
            if _report_is_today((coordinator.data or {}).get("report_time")):
                return

    entry.async_on_unload(lambda: cancel_daily and cancel_daily())
    entry.async_on_unload(coordinator.async_add_listener(_async_schedule_daily))


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    api = ZktrqGasApi(entry.data[CONF_ACCOUNT])
    options = entry.options

    async def async_update_data():
        try:
            return await hass.async_add_executor_job(api.get)
        except ZktrqGasError as err:
            raise UpdateFailed(str(err)) from err

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        name=DOMAIN,
        update_method=async_update_data,
        update_interval=timedelta(
            hours=options.get(CONF_UPDATE_INTERVAL_HOURS, DEFAULT_UPDATE_INTERVAL_HOURS)
        ),
    )
    await coordinator.async_config_entry_first_refresh()

    if options.get(CONF_CATCH_UP, DEFAULT_CATCH_UP):
        _async_setup_catch_up(
            hass,
            entry,
            coordinator,
            options.get(CONF_CATCH_UP_DELAY_MINUTES, DEFAULT_CATCH_UP_DELAY_MINUTES),
        )

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id)
    return unloaded
