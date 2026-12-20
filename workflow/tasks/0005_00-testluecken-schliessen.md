---
schema: Aufgabe
schema_version: 1.0
number: "5"
type: Wartung
title: Testlücken schließen
status: Bereit
priority: Mittel
modules: [items]
---

## Beschreibung

Ohne eigene Tests sind die Api- und Listener-Klassen der Items, `SyncEntity`, `SyncPerson`, `SyncArea`, `ItemEntity` und `ApiCategory`; Ebenen 1 und 2 decken sonst Items, Services und SaveLoadAdapter ab.

## Ziel

Jede Api, jeder Listener und jeder Sync der Items hat Tests der Ebene 1 oder 2, soweit sie ohne Home Assistant gehen.
