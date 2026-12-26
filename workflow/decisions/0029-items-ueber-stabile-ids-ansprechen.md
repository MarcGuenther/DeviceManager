---
schema: Entscheidung
schema_version: 1.1
number: "29"
title: Items über stabile IDs ansprechen
modules: [items]
keywords: [ID, Geräte-ID, entity_id, Registry-ID, Unterbereich, Kennung]
---

**Frage:** Welche ID benutzt der Device Manager für seine Items?

**Entscheidung:** Immer eine, die sich nicht ändert: beim Gerät die Geräte-ID (nicht die Kennungen der Integration), bei der Entität die Registry-ID (nicht die sichtbare `entity_id`), bei Kategorie und Unterbereich eine eigene zufällige ID, auch wenn der Unterbereich in Home Assistant einen Bereich hat. Panel und Events nennen die `entity_id`; übersetzt wird im SaveLoadAdapter.

**Grund:** Umbenennen oder ein anderer Modus der Unterbereiche darf keine Zuordnung verlieren.
