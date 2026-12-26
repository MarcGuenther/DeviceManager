---
schema: Entscheidung
schema_version: 1.1
number: "3"
title: Namensschema bei Vererbung
modules: [general]
keywords: [Namen, Vererbung, Klassenname, Enum, Fehlerklasse]
---

**Frage:** Wie heißen abgeleitete Klassen?

**Entscheidung:** Eine abgeleitete Klasse übernimmt den Namen ihrer Basisklasse und hängt ein Wort an (`Item` → `ItemDevice`, `SaveLoadAdapter` → `SaveLoadAdapterDevice`, `Error` → `ErrorNotFound`). Beginnt ein Name mit einer vorhandenen Klasse, erbt sie davon; Hilfsklassen ohne Vererbung beginnen nie so (`DeviceMemberKey`, `TimestampHistory`). Enums beginnen mit `Enum`. Vermieden werden Endungen, die schon belegt sind: `…Manager`, `…Registry`, `…Store`.

**Grund:** Die Vererbung steht im Namen, und alle Klassen einer Familie stehen in Dateilisten beieinander. Gilt in allen Projekten des Nutzers. Item statt CoreObject, weil kürzer und Object, Entity, Model, Entry, Core in HA oder Python belegt sind.

**Verworfen:** Fehlerklassen mit `Error` am Ende nach PEP 8 (`NotFoundError`); das Schema hält alle Fehlerklassen beieinander.
