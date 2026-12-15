"""周口天然气集成的配置流程。"""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow

from .api import ZktrqGasApi, ZktrqGasError
from .const import CONF_USERINFO_ID, DOMAIN


class ZktrqGasConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors: dict[str, str] = {}
        if user_input is not None:
            self._async_abort_entries_match({CONF_USERINFO_ID: user_input[CONF_USERINFO_ID]})
            try:
                data = await self.hass.async_add_executor_job(
                    ZktrqGasApi(user_input[CONF_USERINFO_ID]).get
                )
            except ZktrqGasError:
                errors["base"] = "invalid_id"
            except Exception:  # 网络抖动等未知错误
                errors["base"] = "cannot_connect"
            else:
                title = f"周口燃气 {data.get('user_name') or data.get('meternumber')}"
                return self.async_create_entry(title=title, data=user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_USERINFO_ID): str}),
            errors=errors,
        )
