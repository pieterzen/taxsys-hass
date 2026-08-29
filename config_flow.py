"""Config flow for the Taxsys integration.

Collects username, password (plaintext — hashed here before storing),
company code, and language. The password is salted and hashed with
SHA-512 before being written to config_entry.data, so the plaintext
never persists in the HASS store.
"""

import hashlib
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.core import HomeAssistant

from .const import DOMAIN, DEFAULT_COMPANY, DEFAULT_SALT, DEFAULT_LANGUAGE

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required("username"): str,
        vol.Required("password"): str,
        vol.Optional("company_code", default=DEFAULT_COMPANY): str,
        vol.Optional("language", default=DEFAULT_LANGUAGE): vol.In(["nl", "en"]),
    }
)


def _hash_password(plaintext: str, salt: str = DEFAULT_SALT) -> str:
    """Return SHA-512 hex digest of (salt + plaintext), matching the portal's JS."""
    return hashlib.sha512((salt + plaintext).encode()).hexdigest()


class TaxsysConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the initial setup dialog for Taxsys."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            username = user_input["username"].strip()
            password = user_input["password"]
            company = user_input.get("company_code", DEFAULT_COMPANY).strip()
            language = user_input.get("language", DEFAULT_LANGUAGE)

            if not username:
                errors["username"] = "username_required"
            if not password:
                errors["password"] = "password_required"

            if not errors:
                # Hash the password now; never store plaintext.
                password_hash = await self.hass.async_add_executor_job(
                    _hash_password, password
                )
                data = {
                    "username": username,
                    "password_hash": password_hash,
                    "company_code": company,
                    "language": language,
                }
                await self.async_set_unique_id(f"taxsys_{company}_{username}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"Taxsys ({company})", data=data
                )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )
