---
schema: Entscheidung
schema_version: 1.1
number: "21"
title: Lieber Duplizierung als aufgeblähte Struktur
modules: [general]
keywords: [Struktur, Basisklasse, Duplizierung, Mehrfachvererbung]
---

**Frage:** Wird gleicher Code in zwei Items in eine gemeinsame Basis gezogen?

**Entscheidung:** Nicht um jeden Preis: Etwas Duplizierung (z. B. die Infos in Gerät und Entität) ist besser als Mehrfachvererbung oder viele Basen. Vor dem Vorschlag einer neuen Basis werden alle möglichen Ableitungen im Code geprüft.

**Grund:** Entschieden, als der Info-Baustein gestrichen wurde; eine Basis für nur einen Teil der Kandidaten hätte die Struktur aufgebläht.
