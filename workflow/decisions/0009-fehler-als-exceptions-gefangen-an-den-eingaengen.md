---
schema: Entscheidung
schema_version: 1.0
number: "9"
title: "Fehler als Exceptions, gefangen an den Eingängen"
modules: [framework, items]
keywords: [Fehler, Exception, Error, Eingang]
---

**Frage:** Wie werden Fehler gemeldet und wo gefangen?
**Entscheidung:** Fehler sind Exceptions der Klassen `ErrorNotFound`, `ErrorRule`, `ErrorRelation`, `ErrorSource` (Basis `Error` mit `code` und Text). Jede Ebene wirft ihre Art: Item `ErrorRule`, Service `ErrorNotFound`/`ErrorRelation`, SaveLoadAdapter übersetzt Fehler der Quellen in `ErrorSource`. Gefangen wird nur an den Eingängen: Api schickt Code und Text ans Panel, Listener schreibt eine Warnung ins Log. Programmfehler werden nicht gefangen.
**Grund:** Das Item schützt seine Regeln selbst; oberhalb des SaveLoadAdapters kennt niemand HA-Fehler. Einzelheiten: Class Scheme.md, 1.10.
