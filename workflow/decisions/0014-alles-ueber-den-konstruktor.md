---
schema: Entscheidung
schema_version: 1.1
number: "14"
title: Alles über den Konstruktor
modules: [framework, items]
keywords: [Konstruktor, Injection, Composition Root, DeviceManager, Factory]
---

**Frage:** Wie bekommen Klassen, was sie brauchen, und wer erzeugt sie?

**Entscheidung:** Was eine Klasse braucht, bekommt sie im Konstruktor; keine holt sich etwas aus `hass.data`. Dauerhafte Objekte erzeugt nur `DeviceManager` (Composition Root), Items und Infos nur der SaveLoadAdapter, Member das Item über `_add_member()`, Converter einmal als Konstante im Modul. Der Konstruktor arbeitet nicht (kein Lesen, kein `await`, keine Anmeldung, keine Fachregeln). Keine Interfaces je Klasse und keine zentrale Factory; ein Protocol entsteht erst bei einer zweiten Umsetzung.

**Grund:** Python erzwingt weniger als C#; die Regeln legen fest, was der Compiler dort sicherstellt. Eine Klasse austauschen heißt eine Zeile in `DeviceManager` ändern. Schreibweise: Skill `code-style-python`, Abschnitt Konstruktor.
