---
schema: Entscheidung
schema_version: 1.1
number: "15"
title: Home Assistant hinter Protocols
modules: [framework]
keywords: [Home Assistant, Protocol, Test, Windows, framework/ha]
---

**Frage:** Wie bleibt der Code ohne Home Assistant testbar?

**Entscheidung:** Was der Code von Home Assistant braucht (Registries, Event-Bus, Zustände, Config-Entries), beschreibt ein Protocol in `framework/ha/` (mit Properties und `Sequence` wegen Kovarianz); die HA-Umsetzung liegt in einer eigenen Datei (`event_bus.py`, `event_bus_ha.py`), Funktionen von HA kommen per Injection.

**Grund:** Home Assistant lässt sich unter Windows nicht installieren; so laufen die Testebenen 1 und 2 ohne HA. Die zweite Umsetzung ([E14](0014-alles-ueber-den-konstruktor.md)) sind die Tests.
