---
schema: Ordner und Dateien
schema_version: 1.0
---

## .claude/skills/

**Zweck:** Projekteigene Skills, z. B. `code-style-python-device-manager`.
**Festlegung:** Nur Code-Styles des Projekts (E22 des Workflows); Basis- und
Sprach-Code-Style liegen im Home-Repository.

## assets/

**Zweck:** Quelldateien der Icons (SVG, große PNG).
**Festlegung:** Was die Integration ausliefert, liegt in
`custom_components/device_manager/brand/`; hier nur die Vorlagen.

## Claude outputs/

**Zweck:** Von Claude erzeugte Entwürfe und Vorschaubilder der Icons.
**Festlegung:** Nur Ablage zum Ansehen; nichts darin wird ausgeliefert.

## custom_components/device_manager/

**Zweck:** Quellordner der Integration, von Home Assistant vorgegeben; direkt
darin `__init__.py`, `config_flow.py`, `manifest.json`.
**Festlegung:** Direkt darin steht nur, was Home Assistant hier verlangt; der
übrige Code gehört in die Sprachordner (E29 des Workflows).

## custom_components/device_manager/brand/

**Zweck:** Logo der Integration für Home Assistant.
**Festlegung:** Von Home Assistant vorgegebene Namen (`icon.png`,
`icon@2x.png`).

## custom_components/device_manager/python/

**Zweck:** Sprachordner des Python-Codes mit den Modulen der Architektur.
**Festlegung:** Direkt darin liegen nur `device_manager.py` (erzeugt und
verbindet alle dauerhaften Objekte) und `const.py` (gemeinsame Konstanten),
die zu keinem Modul gehören (E26).

## custom_components/device_manager/translations/

**Zweck:** Texte des Einrichtungsdialogs, von Home Assistant vorgegeben.
**Festlegung:** Je Sprache eine Datei (`de.json`, `en.json`).

## tests/fixtures/

**Zweck:** Beispieldateien für Tests, z. B. unsere Datei in Version 1 und 2.
**Festlegung:** Nur Testdaten, kein Code.

## workflow/

**Zweck:** Alles Festgehaltene des Workflows: Steckbrief, Glossar,
Architektur, Entscheidungen, Issues.
**Festlegung:** Aufbau nach den Schemas in `~/.claude/workflow/schemas/`.
