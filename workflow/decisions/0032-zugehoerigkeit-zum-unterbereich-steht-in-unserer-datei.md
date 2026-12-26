---
schema: Entscheidung
schema_version: 1.1
number: "32"
title: Zugehörigkeit zum Unterbereich steht in unserer Datei
modules: [items]
keywords: [Unterbereich, sub_area_id, SyncArea, Modus, Bereich]
---

**Frage:** Woran erkennt der Device Manager, zu welchem Unterbereich ein Gerät gehört?

**Entscheidung:** In allen Modi an `sub_area_id` in unserer Datei; den passenden HA-Bereich setzt `SyncArea`. Verschiebt jemand das Gerät in Home Assistant, folgt `sub_area_id` dem neuen Bereich.

**Grund:** Ein Wechsel des Modus ändert so nur die Darstellung in Home Assistant, nie die Zugehörigkeit.
