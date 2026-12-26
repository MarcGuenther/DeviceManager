---
schema: Entscheidung
schema_version: 1.1
number: "28"
title: Daten gelöschter Geräte bleiben 30 Tage
modules: [framework, items]
keywords: [Gelöscht, Aufbewahrung, deleted_at, ItemDeletable, Gerät, Entität]
---

**Frage:** Was geschieht mit unseren Daten, wenn ein Gerät oder eine Entität in Home Assistant gelöscht wird?

**Entscheidung:** Sie bleiben 30 Tage erhalten (`ItemDeletable`, `deleted_at`) und gelten wieder, sobald dieselbe ID zurückkommt; danach werden sie entfernt, geprüft beim Start und täglich. Personen haben keine Frist: Ihre Daten und Zuordnungen verschwinden sofort.

**Grund:** Home Assistant vergibt beim Neueinbinden dieselbe ID wieder, bei einer neu angelegten Person dagegen immer eine neue.

**Verworfen:** Eigene Kennungen (`identifiers`) merken, um Geräte wiederzuerkennen; Gefahr falscher Treffer.
