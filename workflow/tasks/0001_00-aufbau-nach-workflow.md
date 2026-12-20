---
schema: Aufgabe
schema_version: 1.0
number: "1"
type: Umbau
title: Aufbau nach Workflow
status: Bereit
priority: Hoch
---

## Beschreibung

Der Code folgt noch nicht dem Aufbau aus Quellordner, Sprachordnern und Modulen; die Architektur ist deshalb noch leer.

Vorgeschlagener Baum (E29 und E30 des Workflows):

```
custom_components/device_manager/
├── __init__.py, config_flow.py, manifest.json   von Home Assistant vorgegeben
├── brand/, translations/                        von Home Assistant vorgegeben
├── python/
│   ├── framework/
│   ├── items/
│   ├── panel/
│   └── device_manager.py, const.py               Ort im Konzept klären (eigenes Modul?)
└── javascript/
    └── frontend/                                 device-manager-panel.js, panel/
tests/
├── python/framework/, python/items/, python/panel/
├── javascript/frontend/
└── fixtures/
```

Mitzuziehen: Importe, `conftest.py`, `check.ps1`, `pyproject.toml`, der Pfad des Panels in `__init__.py`, [E6](../decisions/0006-ordner-und-dateien-der-items.md).

## Ziel

Der Code liegt in `python/` und `javascript/` unter dem Quellordner, die Tests im selben Baum unter `tests/`, die Architektur ist eingetragen und `workflow.py check` meldet nichts; das Verhalten ist unverändert.
