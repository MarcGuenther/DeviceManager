---
schema: Entscheidung
schema_version: 1.1
number: "27"
title: Gleiche Namen bekommen eine Ziffer ohne Klammern
modules: [framework, items]
keywords: [Name, Zähler, Ziffer, Konflikt, Label, Bereich, Etage, Kategorie]
---

**Frage:** Was geschieht, wenn der Device Manager einen Namen vergibt, den es schon gibt?

**Entscheidung:** Überall dieselbe Schreibweise: Der neue Name bekommt „ 2“, „ 3“ … ohne Klammern (`unique_name()`), bei gepflegten Labels und Bereichen ebenso wie bei selbst angelegten Bereichen, Etagen und Labels und bei Unterkategorien, die beim Löschen hochrücken. Der erste behält seinen Namen und wird nie rückwirkend umbenannt. Nur bei gepflegten rücken die Ziffern nach, wenn sich ein Konflikt auflöst (niedrigste Nummer zuerst). Beim Anlegen und Umbenennen einer Kategorie wird ein doppelter Name dagegen abgelehnt.

**Grund:** Eine Schreibweise für alle Fälle, kompakt und ohne Lücken; bestehende Namen in Home Assistant bleiben stabil.
