"""Device Manager: eigene Geräteverwaltung."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import (
    BRAND_URL,
    DOMAIN,
    PANEL_ELEMENT,
    PANEL_ICON,
    PANEL_JS,
    PANEL_TITLE,
    PANEL_URL_PATH,
    STATIC_URL,
)

_LOGGER = logging.getLogger(__name__)

# Diese Integration wird nur über die Oberfläche eingerichtet, nicht über YAML.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Wird einmal beim Start aufgerufen: Frontend-Dateien und API bereitstellen."""
    # Ordner "frontend" unter /device_manager_static im Browser verfügbar machen
    frontend_dir = Path(__file__).parent / "frontend"
    brand_dir = Path(__file__).parent / "brand"
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(STATIC_URL, str(frontend_dir), cache_headers=False),
            # Logo (brand/icon.png) für den Kopf des Panels
            StaticPathConfig(BRAND_URL, str(brand_dir), cache_headers=False),
        ]
    )

    # WebSocket-Befehl, über den das Panel mit dem Backend spricht
    websocket_api.async_register_command(hass, ws_info)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Wird aufgerufen, wenn die Integration eingerichtet wird: Panel anlegen."""
    # Version steht nur in manifest.json und wird von dort gelesen
    integration = await async_get_integration(hass, DOMAIN)
    version = str(integration.version)
    hass.data[DOMAIN] = {"version": version}

    await panel_custom.async_register_panel(
        hass,
        webcomponent_name=PANEL_ELEMENT,
        frontend_url_path=PANEL_URL_PATH,
        module_url=f"{STATIC_URL}/{PANEL_JS}?v={version}",
        sidebar_title=PANEL_TITLE,
        sidebar_icon=PANEL_ICON,
        require_admin=True,
    )
    _LOGGER.debug("Device Manager Panel registriert")
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Wird aufgerufen, wenn die Integration entfernt wird: Panel wieder löschen."""
    frontend.async_remove_panel(hass, PANEL_URL_PATH)
    hass.data.pop(DOMAIN, None)
    return True


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/info"})
@callback
def ws_info(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Liefert Grunddaten an das Panel (Stufe 1: nur zum Testen der Verbindung)."""
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)
    connection.send_result(
        msg["id"],
        {
            "version": hass.data[DOMAIN]["version"],
            "device_count": len(device_registry.devices),
            "entity_count": len(entity_registry.entities),
        },
    )
