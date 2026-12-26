---
schema: Entscheidung
schema_version: 1.1
number: "23"
title: Kein Import aus Device Tools
modules: [items, frontend]
keywords: [Device Tools, Import, Überschreiben, device_tools]
---

**Frage:** Wird der Import aus Device Tools den Nutzern angeboten?

**Entscheidung:** Vorerst nicht. Schalter „Überschreiben ein/aus“ und Import-Assistent sind im Panel ausgeblendet (`DT_MIGRATION_OFFERED = false`); die Daten bewahrt der Abschnitt `device_tools` unserer Datei, die Vorbereitung im Code darf bleiben.

**Grund:** Der Nutzer hat selbst schon umgestellt; ob und wann der Import kommt, ist offen (eigenes Issue).
