---
schema: Entscheidung
schema_version: 1.0
number: "1"
title: Sechs Rollen je Item
modules: [framework, items]
keywords: [Item, Service, SaveLoadAdapter, Sync, Api, Listener, Rolle]
---

**Frage:** Wie werden die Zuständigkeiten rund um ein Item auf Klassen verteilt?
**Entscheidung:** Sechs Rollen, jede in eigenen Klassen: Item (Member, Regeln, Änderungen), SaveLoadAdapter (einziger Zugang zu den Quellen, entscheidet nichts), Service (führt Befehle und Events aus), Sync (gleicht Home Assistant an), Api (Eingang für Panel-Befehle), Listener (Eingang für HA-Events). Einen Service bekommen nur Items, die man im Panel direkt bearbeitet; kleine Bausteine eines Items werden über dessen Service geändert, Zuständigkeiten ohne Item (z. B. `ServicePanel`) sind eigene Services.
**Grund:** Klar getrennte Zuständigkeiten (Leitlinie 7); jede Rolle lässt sich für sich prüfen und austauschen. Einzelheiten: Class Scheme.md, 1.5.
