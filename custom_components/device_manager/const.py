"""Konstanten für Device Manager."""

from typing import Final

DOMAIN: Final = "device_manager"

# Name des Eintrags in der Seitenleiste, erreichbar unter /device-manager
PANEL_URL_PATH: Final = "device-manager"
PANEL_TITLE: Final = "Device Manager"
PANEL_ICON: Final = "mdi:devices"
PANEL_ELEMENT: Final = "device-manager-panel"

# Unter dieser URL liefert Home Assistant den Ordner "frontend" aus
STATIC_URL: Final = "/device_manager_static"
PANEL_JS: Final = "device-manager-panel.js"

# Unter dieser URL liefert Home Assistant den Ordner "brand" aus (Logo im Panel-Kopf)
BRAND_URL: Final = "/device_manager_brand"

# Home Assistant speichert unsere Datei unter <config>/.storage/device_manager;
# sie ist automatisch im HA-Backup. Die Version steht in StoreSourceFile (3.9).
STORAGE_KEY: Final = DOMAIN

# Event, das nach jeder Änderung gefeuert wird. Das Panel lauscht darauf und
# lädt neu, damit mehrere geöffnete Browserfenster synchron bleiben.
EVENT_UPDATED: Final = "device_manager_updated"

# Feste Kategorie für Geräte ohne Zuordnung. Wird nicht gespeichert, sondern
# ergibt sich aus "keine Kategorie".
UNASSIGNED_ID: Final = "unassigned"

# So viele Tage bleiben unsere Daten eines in HA gelöschten Geräts oder einer
# gelöschten Entität erhalten, falls es mit derselben ID zurückkommt.
DELETED_KEEP_DAYS: Final = 30
