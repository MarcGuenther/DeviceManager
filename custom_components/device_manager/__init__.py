"""Device Manager: eigene Geräteverwaltung (Class Scheme.md, 3.12).

Die drei Pflichtfunktionen von HA rufen nur ``DeviceManager`` auf.
"""

from collections.abc import Callable
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import BRAND_URL, DOMAIN, PANEL_ELEMENT, PANEL_ICON, PANEL_JS, PANEL_TITLE, PANEL_URL_PATH, STATIC_URL
from .device_manager import API_KINDS, DeviceManager
from .framework.api import Api
from .framework.api.api_command_ha import register_commands

# Diese Integration wird nur über die Oberfläche eingerichtet, nicht über YAML.
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type DeviceManagerConfigEntry = ConfigEntry[DeviceManager]


async def async_setup(hass: HomeAssistant,
                      config: ConfigType) -> bool:
    """Einmal beim Laden: Frontend-Dateien bereitstellen, alle ``@command``-Methoden anmelden (3.10)."""
    # Die Version im Pfad gilt auch für die Teildateien, die das Panel per
    # import nachlädt: Nach einem Update holt der Browser alle neu.
    version = await _version(hass)
    root = Path(__file__).parent
    await hass.http.async_register_static_paths([StaticPathConfig(f"{STATIC_URL}/v{version}",
                                                                  str(root / "frontend"),
                                                                  cache_headers=False),
                                                 StaticPathConfig(BRAND_URL,
                                                                  str(root / "brand"),
                                                                  cache_headers=False)])
    register_commands(hass,
                      DOMAIN,
                      API_KINDS,
                      _find_api(hass))
    return True


async def async_setup_entry(hass: HomeAssistant,
                            entry: DeviceManagerConfigEntry) -> bool:
    """Beim Einrichten: ``DeviceManager`` starten, Panel anmelden."""
    manager = DeviceManager(hass=hass,
                            config_entry_id=entry.entry_id)  # für eigene Geräte (3.2)
    await manager.start()
    entry.runtime_data = manager
    await panel_custom.async_register_panel(hass,
                                            webcomponent_name=PANEL_ELEMENT,
                                            frontend_url_path=PANEL_URL_PATH,
                                            module_url=f"{STATIC_URL}/v{await _version(hass)}/{PANEL_JS}",
                                            sidebar_title=PANEL_TITLE,
                                            sidebar_icon=PANEL_ICON,
                                            require_admin=True)
    return True


async def async_unload_entry(hass: HomeAssistant,
                             entry: DeviceManagerConfigEntry) -> bool:
    """Beim Entladen: ``DeviceManager`` anhalten, Panel löschen."""
    await entry.runtime_data.stop()
    frontend.async_remove_panel(hass,
                                PANEL_URL_PATH)
    return True


async def _version(hass: HomeAssistant) -> str:
    """Versionsnummer aus manifest.json (HA hält sie zwischengespeichert)."""
    return str((await async_get_integration(hass, DOMAIN)).version)


def _find_api(hass: HomeAssistant) -> Callable[[type[Api]], Api | None]:
    """Laufendes Api-Objekt zur Klasse; ``None``, solange kein ``DeviceManager`` läuft."""
    def find(kind: type[Api]) -> Api | None:
        for entry in hass.config_entries.async_entries(DOMAIN):
            if entry.state is ConfigEntryState.LOADED:
                manager: DeviceManager = entry.runtime_data
                return manager.api(kind)
        return None
    return find
