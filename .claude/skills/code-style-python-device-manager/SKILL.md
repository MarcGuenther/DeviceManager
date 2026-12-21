---
name: code-style-python-device-manager
description: Python-Stil nur für den Device Manager, ergänzt code-style-python. Immer zusammen mit code-style-python verwenden, wenn in diesem Projekt Python-Code geschrieben, geändert oder auf Stil geprüft wird.
---

# Code Style Python – Device Manager

Erweitert `code-style-python`; bei Widerspruch gilt dieser Skill. Musterdateien:
`custom_components/device_manager/python/items/category/`.

## Namen

- Zugelassene Abkürzungen: `ha` (Home Assistant), `dm` (Device Manager), `hass`,
  `hw`, `sw`, `id`, `json`, `api`, `url`, `str`, `int`, `bool`.
- Klassennamen nach `Class Scheme.md`, 1.6.
- Angezeigte Texte sind deutsch.

## Dateien und Ordner

- Aufbau nach `Class Scheme.md`, 1.8.
- Unter `items/` heißt die Datei nach Item und Rolle, nicht nach der Klasse:
  `ServiceDevice` steht in `item_device__service.py`.
- Interface und Implementierung bleiben getrennt, wenn nur die Implementierung
  Home Assistant importiert (`event_bus.py`, `event_bus_ha.py`).

## Regionen

- Bei Items stehen die Member im Konstruktor; die Region `member` enthält nur
  Konstanten.

## Docstrings

- Der Klassen-Docstring verweist aufs Konzept: `(Class Scheme.md, 2.4)`.
- Getter und Methoden eines Items, auch private, beginnen mit der Quelle der
  Member, die sie betreffen: `[HA]`, `[DM]` oder `[INFO]` (Werte von
  `EnumMemberSource`). Betreffen sie mehrere Quellen, steht kein Kennzeichen.

## Konstanten

- Die gemeinsame Datei ist `const.py` (`DOMAIN`, URLs, Speicherschlüssel,
  Event-Namen).

## Enums

- Abbilder von HA-Typen: `framework/ha/enum_<ha_name>.py`, Klasse `Enum` +
  HA-Name (`EnumDeviceEntryDisabler`), immer `StrEnum`.
- Eigene Enums liegen beim Item: `items/settings/item_settings__enum_subarea_mode.py`.
- Unbekannter Wert von außen: wird `UNKNOWN` mit Warnung im Log; das Laden
  scheitert nicht. `UNKNOWN` wird nie zurückgeschrieben.

## Geltung

- In `panel/` gelten vorerst nur die Regeln zu Konstanten und Enums.

## Prüfung

- `.\check.ps1` führt alle Prüfwerkzeuge aus; Einstellungen in `pyproject.toml`,
  die von `pycodestyle` in `check.ps1`.
