---
schema: Aufgabe
schema_version: 1.0
number: "2"
type: Umbau
title: OOP-Überarbeitung abschließen
status: Zurückgestellt
priority: Hoch
modules: [framework, items]
reason: Übernommen beim Einstieg in den Workflow
last_phase: Umsetzung
last_commit: 23ec9eb
---

## Beschreibung

Die objektorientierte Überarbeitung nach `Class Scheme.md` ist umgesetzt und umgeschaltet; offen sind die am 2026-12-16 geänderten Stilregeln im Code und der Test in Home Assistant.

## Ziel

Der ganze Python-Code außer `panel/` folgt den aktuellen Stilregeln, und der Nutzer hat ihn in Home Assistant getestet.

## Aktueller Stand

**Erledigt:** Framework, alle Items, Syncs, `ServicePanel`, `DeviceManager`
und `MigrationVersion2` umgesetzt; auf den neuen Code umgeschaltet (0.18.0),
alte Module gelöscht. Stilregeln vom 2026-12-15 auf `framework/`, `items/`,
`device_manager.py`, `__init__.py` und `config_flow.py` angewendet (0.21.11);
`items/category/` ist die Vorlage. Stilregeln danach in die Skills
`code-style-python` und `code-style-python-device-manager` überführt; alles
gepusht bis 23ec9eb.
**Nächster Schritt:** Die am 2026-12-16 geänderten Regeln im Code umsetzen
(außer `panel/`), je Regel ein Schritt, vorher die Freigabe des Nutzers:
Getter mit Parametern in die Region `getter` (z. B. `ItemCategory.effective_*`);
`match`/`case` schon ab zwei Zweigen auf denselben Wert; lokale Variablen mit
Typ, `Final[<typ>]` statt `Final`; eine Leerzeile zwischen Membern, auch
zwischen Enum-Werten; Abkürzungen ausschreiben (`msg`, `err`, `attr`, `arg`,
`data_func`, `delete_subs`, `PANEL_JS`, `n`, Importkürzel `dr`, `ar`, `er`,
`fr`, `lr`, `cv`, `vol`, `dt_util`); `device_manager.py` enthält zwei
Klassen; ruff `E501` in `pyproject.toml` abschalten (120 Zeichen gelten nur
für Parameter). Danach Test in Home Assistant durch den Nutzer: Panel lädt,
Protokoll nach Neustart; Kategorie anlegen, umbenennen, verschieben,
löschen; Gerät mit eigenen Daten löschen und wieder hinzufügen.
**Offene Fragen:** Ob der Umbau nach Workflow (#1) vorher kommt; ungeprüft
in Home Assistant sind außerdem Sensor → Diagnose/Konfiguration (0.19.1),
Kategorie nach Neustart und die neue ⇄-Übersicht.
