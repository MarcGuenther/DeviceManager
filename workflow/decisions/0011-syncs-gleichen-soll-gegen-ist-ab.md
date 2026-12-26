---
schema: Entscheidung
schema_version: 1.1
number: "11"
title: Syncs gleichen Soll gegen Ist ab
modules: [framework, items]
keywords: [Sync, Abgleich, Soll, Ist, idempotent]
---

**Frage:** Wie gleicht der Device Manager Home Assistant an seine Daten an?

**Entscheidung:** Ein Sync berechnet das Soll aus unseren Daten, liest das Ist und schreibt nur die Unterschiede. Er vergleicht immer den Gesamtzustand, ist idempotent, ist kein Eingang und hat keinen eigenen Rahmen. Alle Services bekommen dieselbe Liste in fester Reihenfolge: `SyncEntity` → `SyncPerson` → `SyncArea` → `SyncLabel`.

**Grund:** Kein Service muss die Folgen seiner Änderung kennen; eigene Änderungen lösen Events aus, der folgende Durchlauf findet nichts mehr zu tun, es entsteht keine Schleife.
