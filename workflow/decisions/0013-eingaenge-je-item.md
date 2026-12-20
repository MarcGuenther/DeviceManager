---
schema: Entscheidung
schema_version: 1.0
number: "13"
title: Eingänge je Item
modules: [framework, items]
keywords: [Api, Listener, WebSocket, Event, Eingang]
---

**Frage:** Wie kommen Befehle des Panels und Events von Home Assistant zum Service?
**Entscheidung:** Je Item eine Api-Klasse (eine Methode je WebSocket-Befehl, Schema und Admin-Recht am Befehl) und eine Listener-Klasse (meldet Events an und ab, `_call_delayed` fasst Aufrufe innerhalb einer Sekunde zusammen). `ListenerSystem` übernimmt Start von HA und täglichen Zeitgeber. Eingänge entscheiden und ändern nichts selbst; sie liegen im Ordner ihres Items.
**Grund:** Klare Übergabe an genau einen Service; die Verzögerung fasst Folge-Events eigener Änderungen zusammen. Einzelheiten: Class Scheme.md, 1.12.
