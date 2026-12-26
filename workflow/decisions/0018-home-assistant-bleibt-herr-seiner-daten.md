---
schema: Entscheidung
schema_version: 1.1
number: "18"
title: Home Assistant bleibt Herr seiner Daten
modules: [general]
keywords: [Home Assistant, fremde Daten, Label, Bereich, übernehmen]
---

**Frage:** Wie weit greift der Device Manager in Daten von Home Assistant ein?

**Entscheidung:** Er bearbeitet nur seine eigenen Daten: Fremde Bereiche und Labels werden nie umbenannt oder übernommen; heißt ein fremdes Label wie ein gepflegtes, legt er ein eigenes mit Zähler an. Automationen mit alten Geräte-IDs werden nur aufgelistet. Ungewöhnliches Verhalten meldet er dem Nutzer. Was begonnen ist, wird vollständig gemacht, keine halben Items.

**Grund:** Grundhaltung des Nutzers; der Device Manager soll keine fremden Daten beschädigen.
