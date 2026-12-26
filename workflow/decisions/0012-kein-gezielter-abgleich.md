---
schema: Entscheidung
schema_version: 1.1
number: "12"
title: Kein gezielter Abgleich
modules: [framework]
keywords: [Sync, Abgleich, Laufzeit]
---

**Frage:** Wird nach einer Work nur abgeglichen, was betroffen ist?

**Entscheidung:** Nein: Nach jeder Work laufen alle Syncs.

**Grund:** In einer echten Installation gemessen 0,024 s je Durchlauf mit allen Syncs; ein gezielter Abgleich lohnt die zusätzliche Fehlerquelle nicht.
