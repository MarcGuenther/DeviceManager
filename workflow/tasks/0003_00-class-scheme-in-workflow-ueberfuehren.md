---
schema: Aufgabe
schema_version: 1.0
number: "3"
type: Wartung
title: Class Scheme in workflow überführen
status: Bereit
priority: Mittel
depends_on: ["1"]
---

## Beschreibung

Abschnitt 1 von `Class Scheme.md` steht schon als [E1](../decisions/0001-sechs-rollen-je-item.md) bis [E25](../decisions/0025-version-1-0-0-nach-test-in-home-assistant.md) in `workflow/decisions/`; die Abschnitte 2–3 (Items, Basisklassen) sind noch die Quelle für Einzelheiten. Rund 278 Docstrings und der Code-Style `code-style-python-device-manager` verweisen auf Abschnitte des Dokuments.

## Ziel

Was Abschnitte 2–3 entscheiden, steht als Entscheidung, in der Architektur oder im Code; die Verweise im Code und im Code-Style zeigen darauf, und `Class Scheme.md` (samt `framework.svg`, falls überholt) ist gelöscht.
