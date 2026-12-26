---
schema: Entscheidung
schema_version: 1.1
number: "35"
title: Bei ständigem Zurücksetzen gibt der Device Manager auf
modules: [framework, items, panel]
keywords: [ConflictGuard, Konflikt, Hin und Her, Überschreiben, Device Tools]
---

**Frage:** Was geschieht, wenn ein anderes Werkzeug überschriebene Werte immer wieder zurücksetzt?

**Entscheidung:** Nach mehr als 5 fremden Änderungen in 30 Sekunden gibt der Device Manager das Gerät oder die Entität auf: Der fremde Wert bleibt in Home Assistant stehen, der Sollwert in unserer Datei, der Nutzer bekommt eine Benachrichtigung. Das gilt bis zum Neustart der Integration und steht nur im Arbeitsspeicher.

**Grund:** Sonst überschrieben sich beide Werkzeuge endlos und belasteten Home Assistant; nach einem Neustart ist die Ursache oft behoben.
