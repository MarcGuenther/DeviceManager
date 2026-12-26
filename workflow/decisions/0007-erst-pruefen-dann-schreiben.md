---
schema: Entscheidung
schema_version: 1.1
number: "7"
title: "Erst prüfen, dann schreiben"
modules: [framework, items]
keywords: [Speichern, Reihenfolge, Prüfung, Mehrfachauswahl]
---

**Frage:** In welcher Reihenfolge wird gespeichert, und wann wird geprüft?

**Entscheidung:** Ein Service lädt zuerst alle betroffenen Items und macht alle Prüfungen, erst danach speichert er. Beim Speichern eines Items gehen alle HA-Änderungen in einem Aufruf an Home Assistant, danach in unsere Datei; auf die Platte schreiben beide verzögert selbst. Scheitert das Speichern trotzdem, bricht der Durchlauf ab, Gespeichertes bleibt, die Meldung nennt das Item.

**Grund:** Nur Home Assistant kann ablehnen; geht es zuerst, ist bei einer Ablehnung bei uns noch nichts geändert. Bei Mehrfachauswahl scheitert so nicht Gerät 7, nachdem 1 bis 6 gespeichert sind. Home Assistant kennt keine Transaktionen.
