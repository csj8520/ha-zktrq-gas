"""周口天然气集成的配置流程。"""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow

from .api import ZktrqGasApi, ZktrqGasError, ZktrqGasInvalidKey
from .const import CONF_ACCOUNT, DOMAIN


class ZktrqGasConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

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
