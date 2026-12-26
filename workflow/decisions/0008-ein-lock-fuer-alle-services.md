---
schema: Entscheidung
schema_version: 1.1
number: "8"
title: Ein Lock für alle Services
modules: [framework]
keywords: [Lock, asyncio, Durchlauf, Nebenläufigkeit]
---

**Frage:** Wie wird verhindert, dass zwei Durchläufe sich in die Quere kommen?

**Entscheidung:** Ein `asyncio.Lock` für alle Services, angelegt von `DeviceManager` und übergeben; jeder Durchlauf läuft komplett darunter (laden, ändern, speichern, Syncs).

**Grund:** An jedem `await` kann ein anderer Durchlauf dazwischenkommen; ein Lock je Service reicht nicht, weil Services auch fremde Items ändern. Da Services sich nicht aufrufen und Syncs keinen Rahmen haben, fordert niemand den Lock zweimal an.
