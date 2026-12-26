---
schema: Entscheidung
schema_version: 1.1
number: "38"
title: Fehlerklasse sagt was verletzt ist
modules: [framework, items]
keywords: [Fehler, Exception, Error, ErrorRule, Eingang]
---

**Frage:** Wie werden Fehler gemeldet, welche Klasse wird geworfen und wo wird gefangen?

**Entscheidung:** Fehler sind Exceptions mit der Basis `Error` (`code` und Text). Die Klasse sagt, was verletzt ist, nicht, wer es bemerkt: `ErrorNotFound` (gibt es nicht), `ErrorRule` (eine Regel), `ErrorRelation` (der Zustand eines anderen Items steht im Weg), `ErrorSource` (eine Quelle lehnt ab oder liefert ungültige Daten). Was ein Item allein prüfen kann, prüft es selbst; braucht die Regel andere Items oder betrifft sie den Befehl (doppelter Name, unbekannter Schlüssel), wirft der Service `ErrorRule`. Ist dagegen die Angabe im Befehl in Ordnung und muss der Nutzer erst ein anderes Item ändern, damit er klappt, ist es `ErrorRelation`: Gerät mit Entitäten löschen, Bereich mit Unterbereichen zum Unterbereich machen, Ziel ist selbst zusammengefasst. Fehler der Quellen übersetzt der SaveLoadAdapter. Gefangen wird nur an den Eingängen: Api schickt Code und Text ans Panel, Listener schreibt eine Warnung ins Log. Programmfehler werden nicht gefangen.

**Grund:** Das Item schützt seine Regeln selbst, kennt aber seine Geschwister nicht; oberhalb des SaveLoadAdapters kennt niemand Fehler von Home Assistant.

**Verworfen:** Je Ebene eine feste Fehlerklasse; derselbe Verstoß hieße dann je nach Prüfort anders.
