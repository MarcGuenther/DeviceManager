---
schema: Entscheidung
schema_version: 1.1
number: "24"
title: Zustand der Ansicht im Browser
modules: [frontend]
keywords: [Ansicht, Klappzustand, localStorage, Panel]
---

**Frage:** Wo liegen Zustände der Ansicht, z. B. welche Kategorien aufgeklappt sind?

**Entscheidung:** Nur im Browser (`localStorage`), nicht in unserer Datei.

**Grund:** Es sind keine Daten des Nutzers, und jeder Browser darf seine eigene Ansicht haben.
