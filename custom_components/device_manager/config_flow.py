"""Einrichtungsdialog für Device Manager (Class Scheme.md, 3.12).
Es gibt nichts einzugeben, nur zu bestätigen; die Integration gibt es nur einmal.
"""

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .python.const import DOMAIN


class DeviceManagerConfigFlow(ConfigFlow, domain=DOMAIN):  # type: ignore[misc,call-arg]  # HA ist für mypy Any
    """Einrichtungsdialog für Device Manager (Class Scheme.md, 3.12)."""

    # member
    # region
    VERSION = 1
    """Version des Integrationseintrags, nicht unserer Datei."""
    # endregion

    # methods
    # region
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Erster und einziger Schritt."""
        if self._async_current_entries(): return self.async_abort(reason="single_instance_allowed")
        if user_input is not None: return self.async_create_entry(title="Device Manager", data={})
        return self.async_show_form(step_id="user")
    # endregion
