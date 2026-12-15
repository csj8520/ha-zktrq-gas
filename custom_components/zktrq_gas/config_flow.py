"""周口天然气集成的配置流程。"""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
)

from .api import ZktrqGasApi, ZktrqGasError, ZktrqGasInvalidKey
from .const import (
    CONF_ACCOUNT,
    CONF_CATCH_UP,
    CONF_CATCH_UP_DELAY_MINUTES,
    CONF_UPDATE_INTERVAL_HOURS,
    DEFAULT_CATCH_UP,
    DEFAULT_CATCH_UP_DELAY_MINUTES,
    DEFAULT_UPDATE_INTERVAL_HOURS,
    DOMAIN,
)


class ZktrqGasConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> ZktrqGasOptionsFlow:
        return ZktrqGasOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            self._async_abort_entries_match(user_input)
            try:
                data = await self.hass.async_add_executor_job(
                    ZktrqGasApi(user_input[CONF_ACCOUNT]).get
                )
            except ZktrqGasInvalidKey:
                errors["base"] = "invalid_id"
            except ZktrqGasError:
                errors["base"] = "cannot_connect"
            except Exception:  # 未知异常按连接失败处理
                errors["base"] = "cannot_connect"
            else:
                title = f"周口燃气 {data.get('user_name') or data.get('meternumber')}"
                return self.async_create_entry(title=title, data=user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_ACCOUNT): str}),
            errors=errors,
        )


class ZktrqGasOptionsFlow(OptionsFlowWithReload):
    """选项: 轮询间隔与上报后补拉; 保存后 HA 自动重载集成立即生效。"""

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        options = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_UPDATE_INTERVAL_HOURS,
                        default=options.get(
                            CONF_UPDATE_INTERVAL_HOURS, DEFAULT_UPDATE_INTERVAL_HOURS
                        ),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=2, max=24, step=1, mode=NumberSelectorMode.BOX
                        )
                    ),
                    vol.Required(
                        CONF_CATCH_UP,
                        default=options.get(CONF_CATCH_UP, DEFAULT_CATCH_UP),
                    ): BooleanSelector(),
                    vol.Required(
                        CONF_CATCH_UP_DELAY_MINUTES,
                        default=options.get(
                            CONF_CATCH_UP_DELAY_MINUTES, DEFAULT_CATCH_UP_DELAY_MINUTES
                        ),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=5, max=120, step=5, mode=NumberSelectorMode.BOX
                        )
                    ),
                }
            ),
        )
