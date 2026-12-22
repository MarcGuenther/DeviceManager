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
- Klassennamen nach E3.
- Angezeigte Texte sind deutsch.

## Dateien und Ordner

- Aufbau nach E6.
- Unter `items/` heißt die Datei nach Item und Rolle, nicht nach der Klasse:
  `ServiceDevice` steht in `item_device__service.py`.
- Interface und Implementierung bleiben getrennt, wenn nur die Implementierung
  Home Assistant importiert (`event_bus.py`, `event_bus_ha.py`).

## Regionen

- Bei Items stehen die Member im Konstruktor; die Region `member` enthält nur
  Konstanten.

## Aufbau eines Items

- Schlüssel: Klasse `<Item>MemberKey`, je Member eine Konstante `MemberKey[T]`,
  ohne Regeln `MemberKeySettable[T]`.
- Reihenfolge der Member: nach Quelle `HA`, `DM`, `INFO`.
- Item: `ITEM_NAME` und im Konstruktor je Schlüssel eine Zeile
  `self._add_member(…)`, geordnet wie die Schlüssel. Kein Feld und kein Getter je
  Member.
- Getter nur für abgeleitete Werte und Prüfungen (`display_name`, `can_enable`).
- Methoden nur für Member mit Regeln, alle anderen über `set(key, value)`;
  `set` nie überschreiben.
- Gleiche Namen für gleiche Dinge: `add_labels`/`remove_labels`,
  `set_info`/`reset_info`/`accept_external_info`, `mark_deleted`/`restore`,
  `enable`/`disable`.
- Bleibt die ID in Home Assistant beim Wiederkommen gleich, erbt das Item von
  `ItemDeletable`.

## SaveLoadAdapter und Service

- `load…` wirft `ErrorNotFound` bzw. liefert eine leere Liste, `find…` liefert
  `None`.
- Über einen Verweis: `load_by_<verweis>` (alle Treffer), `find_by_<verweis>`
  (höchstens einer), `load_children` (Bäume).
- `create` legt an, `remove` löscht das Item, `discard` nur den Eintrag in unserer
  Datei.
- Service: Befehle mit Mehrfachauswahl nehmen eine Liste von IDs und laufen in
  einer Work; Methoden für Events von Home Assistant heißen `handle_…`.

## Docstrings

- Kein Verweis aufs Konzept. Der Grund steht im Docstring, wenn er nur diese
  Klasse betrifft.
- Die Kennung einer Entscheidung, z. B. `(E31)`, nur dort, wo der Code ohne den
  Grund unverständlich wäre oder jemand ihn versehentlich „verbessern“ könnte.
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
