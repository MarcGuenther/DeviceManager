---
schema: Aufgabe
schema_version: 1.0
number: "4"
type: Wartung
title: Testebene 3 mit echtem Home Assistant
status: Idee
priority: Mittel
---

## Beschreibung

Tests mit echtem Home Assistant (`pytest-homeassistant-custom-component`) laufen unter Windows nicht; geplant sind WSL oder GitHub Actions bei jedem Push. Danach wird auf `homeassistant.util.json.JsonValueType` umgestellt ([E17](../decisions/0017-eigener-jsonvaluetype-bis-zur-veroeffentlichung.md)).
