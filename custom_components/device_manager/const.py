"""Konstanten für Device Manager."""

DOMAIN = "device_manager"

# Name des Eintrags in der Seitenleiste, erreichbar unter /device-manager
PANEL_URL_PATH = "device-manager"
PANEL_TITLE = "Device Manager"
PANEL_ICON = "mdi:devices"
PANEL_ELEMENT = "device-manager-panel"

# Unter dieser URL liefert Home Assistant den Ordner "frontend" aus
STATIC_URL = "/device_manager_static"
PANEL_JS = "device-manager-panel.js"

# Unter dieser URL liefert Home Assistant den Ordner "brand" aus (Logo im Panel-Kopf)
BRAND_URL = "/device_manager_brand"

# --- Datenhaltung -----------------------------------------------------------
# Home Assistant speichert die Daten als JSON-Datei unter
# <config>/.storage/device_manager. Die Datei ist automatisch im HA-Backup.
STORAGE_KEY = DOMAIN
# Erhöhen, wenn sich der Aufbau der JSON-Datei ändert (dann Migration nötig).
STORAGE_VERSION = 1

# Event, das nach jeder Änderung gefeuert wird. Das Panel lauscht darauf und
# lädt neu, damit mehrere geöffnete Browserfenster synchron bleiben.
EVENT_UPDATED = "device_manager_updated"

# hass.data-Schlüssel: Zeitpunkt, zu dem HA (und damit diese Integration) gestartet ist
BOOT_KEY = f"{DOMAIN}_boot"
# hass.data-Schlüssel: Version aus manifest.json (beim Start einmal gelesen)
VERSION_KEY = f"{DOMAIN}_version"

# Feste Kategorie für Geräte ohne Zuordnung. Wird nicht gespeichert, sondern
# ergibt sich aus "kein Eintrag in assignments".
UNASSIGNED_ID = "unassigned"

DEFAULT_ICON = "mdi:devices"

# Ansichten, für die eine Kategorie ihre Geräte im „Geräte hinzufügen“-Fenster
# anbieten kann. Je Ansicht: True (ja), False (nein), None (wie übergeordnete
# Kategorie; bei Hauptkategorien = nein).
OFFER_VIEWS = ("areas", "labels", "persons")

# Unterbereiche heißen in HA „<Hauptbereich><Trenner><Kurzname>“,
# z. B. „Schlafzimmer · Bett links“ (Punkt auf halber Höhe).
SUB_AREA_SEPARATOR = " · "
MAX_NAME_LENGTH = 50

# Eigenschaften, die sich überschreiben lassen (overrides.py) bzw. die Device
# Tools ändern kann (device_tools_import.py)
DEVICE_ATTRIBUTES = (
    "manufacturer",
    "model",
    "model_id",
    "sw_version",
    "hw_version",
    "serial_number",
    "via_device_id",
    "configuration_url",
    "entry_type",
)
ENTITY_ATTRIBUTES = ("device_id", "entity_category")

# Geräteinformationen, die der Baum im Panel zeigt und bearbeiten lässt
# (der Name kommt extra: er wird in HA direkt als eigener Name gesetzt)
DEVICE_INFO_ATTRS = ("manufacturer", "model", "model_id", "sw_version", "hw_version", "serial_number")

# Kategorien, die beim allerersten Start angelegt werden (danach frei änderbar).
DEFAULT_CATEGORIES = [
    {"id": "devices", "name": "Geräte", "icon": "mdi:devices"},
    {"id": "helpers", "name": "Hilfsgeräte", "icon": "mdi:tools"},
    {"id": "integrations", "name": "Integrationen", "icon": "mdi:puzzle"},
]
