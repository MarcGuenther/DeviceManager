---
schema: Entscheidung
schema_version: 1.0
number: "5"
title: Items leben einen Durchlauf
modules: [framework, items]
keywords: [Lebensdauer, Durchlauf, Item, Singleton]
---

**Frage:** Wie lange leben Items, Services und SaveLoadAdapter?
**Entscheidung:** Items baut der SaveLoadAdapter zu Beginn jedes Durchlaufs frisch aus den Quellen; danach werden sie verworfen, nie aufbewahrt. Services, SaveLoadAdapter, Syncs, Api, Listener und Quellen leben dauerhaft und halten keine Daten von Items, nur Verweise auf ihre Helfer und Zustand des Ablaufs (z. B. den Lock).
**Grund:** Aufbewahrte Items wären veraltet, sobald Home Assistant oder der Nutzer etwas ändert. Einzelheiten: Class Scheme.md, 1.7.
