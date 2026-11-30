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
