
import voluptuous as vol
import homeassistant.helpers.config_flow as config_flow
from .const import DOMAIN

async def async_step_user(hass, user_data):
    if user_data:
        if not user_data.get("username") or not user_data.get("password"):
            return config_flow.UserDialog(
                description="Please provide your login details",
                data_schema=vol.Schema({
                    vol.Required("username"): str,
                    vol.Required("password"): str,
                    vol.Optional("company_code", default="g-wda"): str,
                    vol.Optional("language", default="nl"): vol.In(["en", "nl"]),
                })
            )
        return self.async_create_entry(title=f"Taxsys {user_data['company_code']}", data=user_data)

    return config_flow.UserDialog(
        description="Taxsys Portal Configuration",
        data_schema=vol.Schema({
            vol.Required("username"): str,
            vol.Required("password"): str,
            vol.Optional("company_code", default="g-wda"): str,
            vol.Optional("language", default="nl"): vol.In(["en", "nl"]),
        })
    )
