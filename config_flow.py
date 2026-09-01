"""Config flow for the Taxsys integration.

Collects username, password (plaintext — hashed here before storing),
and company code. The password is salted and hashed with SHA-512 before
being written to config_entry.data, so the plaintext never persists in
the HASS store.

Entity names and UI strings are handled via translations/en.json +
translations/nl.json — no language option needed here.
"""

import hashlib
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.core import HomeAssistant

from .api import TaxsysClient, TaxsysError
from .const import DOMAIN, DEFAULT_COMPANY, DEFAULT_SALT

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required("username"): str,
        vol.Required("password"): str,
        vol.Optional("company_code", default=DEFAULT_COMPANY): str,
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
            username = user_input["username"].strip().lower()
            password = user_input["password"]
            company = user_input.get("company_code", DEFAULT_COMPANY).strip()

            if not username:
                errors["username"] = "username_required"
            elif not password:
                errors["password"] = "password_required"
            else:
                password_hash = await self.hass.async_add_executor_job(
                    _hash_password, password
                )
                # Validate credentials against the live portal before saving.
                client = TaxsysClient(
                    username=username,
                    password_hash=password_hash,
                    company=company,
                )
                try:
                    await self.hass.async_add_executor_job(client.login)
                except TaxsysError as exc:
                    _LOGGER.warning("Taxsys config flow auth error: %s", exc)
                    errors["base"] = "auth_failed"
                except Exception as exc:  # noqa: BLE001
                    _LOGGER.exception("Taxsys config flow unexpected error: %s", exc)
                    errors["base"] = "cannot_connect"

                if not errors:
                    data = {
                        "username": username,
                        "password_hash": password_hash,
                        "company_code": company,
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
