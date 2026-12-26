---
schema: Entscheidung
schema_version: 1.1
number: "19"
title: Gleiche Namen bekommen Zähler
modules: [items]
keywords: [Name, Zähler, Konflikt, Label, Bereich]
---

**Frage:** Was geschieht, wenn eigene Bereiche oder Labels gleich heißen?

**Entscheidung:** Der erste behält seinen Namen, weitere bekommen „ 2“, „ 3“; nie rückwirkend umbenannt. Löst sich ein Konflikt auf, rücken die Zähler nach (niedrigste Nummer zuerst). Gilt nur für Items, die der Device Manager pflegt; dafür speichert er je Item den Grundnamen.

**Grund:** Zähler bleiben kompakt, und der Nutzer sieht keine Lücken.

**Geändert, weil:** Der Code vergab „(2)“ und auch an selbst angelegte Items; der Nutzer will überall eine Ziffer ohne Klammern.

**Auswirkungen:** `unique_name()` wird umgestellt (#3); dass der erste seinen Namen behält, setzt der Code noch nicht um (#23).

**Ersetzt durch:** [E27](../0027-gleiche-namen-bekommen-eine-ziffer-ohne-klammern.md)
