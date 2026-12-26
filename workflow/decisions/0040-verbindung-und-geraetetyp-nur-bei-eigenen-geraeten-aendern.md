---
schema: Entscheidung
schema_version: 1.1
number: "40"
title: Verbindung und Gerätetyp nur bei eigenen Geräten ändern
modules: [items, frontend]
keywords: [Info, Überschreiben, via_device_id, entry_type, configuration_url, Eigenes Gerät]
---

**Frage:** Bei welchen Geräten lassen sich Konfigurations-URL, „Verbunden über“ und Gerätetyp ändern?

**Entscheidung:** Die Konfigurations-URL ist eine Info wie Hersteller oder Modell: bei fremden Geräten überschreibbar, bei eigenen direkt eintragbar. „Verbunden über“ und Gerätetyp sind keine Infos und nur bei eigenen Geräten änderbar.

**Grund:** Einen Link vermisst man auch bei fremden Geräten, etwa bei einer Kamera ohne Adresse. Worüber ein fremdes Gerät erreicht wird und ob es ein Dienst ist, weiß dagegen die Integration am besten; bei eigenen Geräten kann es nur der Nutzer sagen.

**Verworfen:** „Verbunden über“ auch bei fremden Geräten überschreiben: Home Assistant leert den Verweis, wenn das verbundene Gerät gelöscht wird, ein Sollwert bräuchte dafür eine eigene Regel.
