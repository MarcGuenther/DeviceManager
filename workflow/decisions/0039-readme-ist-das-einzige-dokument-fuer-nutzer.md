---
schema: Entscheidung
schema_version: 1.1
number: "39"
title: README ist das einzige Dokument für Nutzer
modules: [general]
keywords: [README, ANLEITUNG, Dokumentation, HACS, Sprache, Nutzer]
---

**Frage:** Welches Dokument richtet sich an Nutzer, und wo steht, was sie nicht wissen müssen?

**Entscheidung:** `README.md` enthält alles, was Nutzer in Home Assistant brauchen, auf Deutsch, solange das Panel nur Deutsch kann. Alles zur Entwicklung steht nur in `workflow/`; `ANLEITUNG.md` entfällt.

**Grund:** Die README ist auf GitHub und in HACS offiziell für die Nutzer zu sehen. Architektur und Regeln stehen schon in `workflow/`, eine weitere Datei wäre doppelt zu pflegen.
