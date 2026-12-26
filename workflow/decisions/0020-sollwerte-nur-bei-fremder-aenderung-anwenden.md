---
schema: Entscheidung
schema_version: 1.1
number: "20"
title: Sollwerte nur bei fremder Änderung anwenden
modules: [items]
keywords: [Überschreiben, Sollwert, Soll gegen Ist, Info]
---

**Frage:** Wann schreibt der Device Manager überschriebene Infos wieder nach Home Assistant?

**Entscheidung:** Nur an den Stellen, an denen jemand anders sie geändert haben kann: beim Start, bei `update` und `create` aus Home Assistant (`apply_overridden`). Ändert die Integration einen überschriebenen Wert, wird er das neue Original und der Sollwert wieder angewendet.

**Grund:** Der Nutzer will keine Schreibvorgänge ohne Anlass. Nach dem Umschalten kamen Sollwerte nach dem Neuladen der Integrationen nicht zurück; das behebt genau dieser Abgleich.
