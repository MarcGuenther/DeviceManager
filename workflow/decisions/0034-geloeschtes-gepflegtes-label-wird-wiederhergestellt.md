---
schema: Entscheidung
schema_version: 1.1
number: "34"
title: Gelöschtes gepflegtes Label wird wiederhergestellt
modules: [items]
keywords: [Label, gepflegt, SyncLabel, Notifier, Löschen]
---

**Frage:** Was geschieht, wenn jemand ein gepflegtes Label in Home Assistant löscht?

**Entscheidung:** Der Device Manager legt es neu an, hängt es wieder an die Geräte und sagt dem Nutzer in einer Benachrichtigung, wo er es abschalten kann. Dauerhaft weg ist es nur über den Device Manager.

**Grund:** Das Label folgt aus Einstellungen und Zuordnungen, die weiter gelten; Home Assistant kennt kein Veto gegen das Löschen.
