---
schema: Entscheidung
schema_version: 1.1
number: "2"
title: Alles geht über das Item
modules: [framework, items]
keywords: [Item, Member, Quelle, Service, SaveLoadAdapter]
---

**Frage:** Wer darf Member ändern und auf Quellen zugreifen?

**Entscheidung:** Member werden nur über das Item geändert: Werte ohne Regeln über `set(key, value)` (nur mit `MemberKeySettable`), alle anderen über fachliche Methoden. Nur SaveLoadAdapter greifen auf Quellen zu (HA-Registries, unsere Datei). Der SaveLoadAdapter schreibt beim Speichern nur geänderte Member, jeweils in ihre Quelle. Die Aufforderung geht immer an den Service, nie zuerst an das Item. Services rufen sich nicht gegenseitig auf; brauchen sie fremde Items, holen sie sie über deren SaveLoadAdapter. Anlegen und Löschen sind eigene Befehle des SaveLoadAdapters.

**Grund:** So gelten die Regeln eines Items immer, auch wenn ein anderer Service es bearbeitet; es wird nie ein Wert überschrieben, den jemand zwischenzeitlich in Home Assistant geändert hat; es entstehen keine Aufrufketten zwischen Services.
