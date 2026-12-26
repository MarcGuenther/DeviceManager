---
schema: Entscheidung
schema_version: 1.1
number: "31"
title: Zusammenfassen steht am Quellgerät
modules: [items]
keywords: [Zusammenfassen, merged_into_id, SyncEntity, Entität, device_pinned]
---

**Frage:** Wo steht, dass Geräte zusammengefasst sind, und wer hängt die Entitäten um?

**Entscheidung:** Der Verweis `merged_into_id` steht am Quellgerät, keine Liste am Ziel. Der Service setzt nur ihn; die Entitäten hängt `SyncEntity` in jedem Durchlauf ans Ziel und nach dem Trennen zurück an ihr Original-Gerät. Von Hand verschobene Entitäten (`device_pinned`) bleiben, wo sie sind.

**Grund:** So kann kein Gerät in zwei Ziele zusammengefasst sein, und auch Entitäten, die die Integration erst später anlegt, kommen ans Ziel.
