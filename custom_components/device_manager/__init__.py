"""Device Manager: eigene Geräteverwaltung."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration
from homeassistant.util import dt as dt_util

from .api import async_register_api
from .const import (
    BOOT_KEY,
    BRAND_URL,
    DOMAIN,
    PANEL_ELEMENT,
    PANEL_ICON,
    PANEL_JS,
    PANEL_TITLE,
    PANEL_URL_PATH,
    STATIC_URL,
    VERSION_KEY,
)
from .ha_sync import HaSync
from .overrides import OverrideEngine
from .store import DeviceManagerStore

_LOGGER = logging.getLogger(__name__)

# Diese Integration wird nur über die Oberfläche eingerichtet, nicht über YAML.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Wird einmal beim Start aufgerufen: Frontend-Dateien und API bereitstellen."""
    # Ordner "frontend" unter /device_manager_static/v<Version> im Browser
    # verfügbar machen. Die Version im Pfad gilt auch für die Teildateien, die
    # das Panel per import nachlädt: Nach einem Update holt der Browser alle neu.
    # Version steht nur in manifest.json und wird von dort gelesen
    version = str((await async_get_integration(hass, DOMAIN)).version)
    hass.data[VERSION_KEY] = version
    frontend_dir = Path(__file__).parent / "frontend"
    brand_dir = Path(__file__).parent / "brand"
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                f"{STATIC_URL}/v{version}", str(frontend_dir), cache_headers=False
            ),
            # Logo (brand/icon.png) für den Kopf des Panels
            StaticPathConfig(BRAND_URL, str(brand_dir), cache_headers=False),
        ]
    )

    # WebSocket-Befehle, über die das Panel mit dem Backend spricht (siehe api.py)
    async_register_api(hass)

    # Startzeit von HA (async_setup läuft einmal je Start). Der Import-Assistent
    # erkennt daran, ob nach dem Entfernen von Device Tools neu gestartet wurde.
    hass.data[BOOT_KEY] = dt_util.utcnow()
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Wird aufgerufen, wenn die Integration eingerichtet wird: Daten laden, Panel anlegen."""
    version = hass.data[VERSION_KEY]  # in async_setup gelesen

    # Kategorien und Zuordnungen aus .storage/device_manager laden (siehe store.py)
    store = DeviceManagerStore(hass)
    await store.async_load()

    # Abgleich mit HA (Personen-Labels, Unterbereiche), siehe ha_sync.py
    sync = HaSync(hass, store)
    for unsub in sync.async_start():
        entry.async_on_unload(unsub)

    # Geräte/Entitäten überschreiben (Ersatz für Device Tools), siehe overrides.py
    engine = OverrideEngine(hass, store)
    for unsub in engine.async_start():
        entry.async_on_unload(unsub)

    hass.data[DOMAIN] = {"version": version, "store": store, "sync": sync, "engine": engine}

    await panel_custom.async_register_panel(
        hass,
        webcomponent_name=PANEL_ELEMENT,
        frontend_url_path=PANEL_URL_PATH,
        module_url=f"{STATIC_URL}/v{version}/{PANEL_JS}",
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
