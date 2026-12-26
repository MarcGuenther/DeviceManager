---
schema: Entscheidung
schema_version: 1.1
number: "9"
title: "Fehler als Exceptions, gefangen an den Eingängen"
modules: [framework, items]
keywords: [Fehler, Exception, Error, Eingang]
---

**Frage:** Wie werden Fehler gemeldet und wo gefangen?

**Entscheidung:** Fehler sind Exceptions der Klassen `ErrorNotFound`, `ErrorRule`, `ErrorRelation`, `ErrorSource` (Basis `Error` mit `code` und Text). Jede Ebene wirft ihre Art: Item `ErrorRule`, Service `ErrorNotFound`/`ErrorRelation`, SaveLoadAdapter übersetzt Fehler der Quellen in `ErrorSource`. Gefangen wird nur an den Eingängen: Api schickt Code und Text ans Panel, Listener schreibt eine Warnung ins Log. Programmfehler werden nicht gefangen.

**Grund:** Das Item schützt seine Regeln selbst; oberhalb des SaveLoadAdapters kennt niemand HA-Fehler. Einzelheiten: Class Scheme.md, 1.10.

**Geändert, weil:** Services werfen zu Recht `ErrorRule`, wenn ein Item die Regel nicht allein prüfen kann.

**Auswirkungen:** Keine am Verhalten; zwei Docstrings nennen die neue Kennung.

**Ersetzt durch:** [E38](../0038-fehlerklasse-sagt-was-verletzt-ist.md)
