---
schema: Entscheidung
schema_version: 1.1
number: "37"
title: Rahmen mit Abgleich nur wenn nötig
modules: [framework, items]
keywords: [Rahmen, Work, Execute-Around, Getter, Abgleich, Event]
---

**Frage:** Wie laufen Lock, Syncs und Event bei einer Änderung ab, und wann dürfen Syncs ausfallen?

**Entscheidung:** Die Basisklasse `Service` legt um jede ändernde Methode den Rahmen: Lock holen, Work, alle Syncs, Event `device_manager_updated`, Lock freigeben. Die abgeleitete Klasse liefert nur die Work. Getter laufen nie über den Rahmen. Die Syncs laufen, wenn sie nötig sind: nach jedem Befehl des Panels (`_run`), und bei Ereignissen aus Home Assistant, wenn die Work etwas geändert hat (`_run_if_changed`) oder die fremde Änderung selbst einen Abgleich braucht (`_run`, z. B. eine umbenannte Person für ihr Label oder eine zurückgekehrte Entität an einem zusammengefassten Gerät). Sonst entfallen Syncs und Event.

**Grund:** Kein Service kann Lock, Syncs oder Event vergessen oder falsch ordnen; ein Event aus einem Getter würde das Panel in eine Schleife schicken. Ereignisse sind oft nur das Echo unseres eigenen Schreibens; ein voller Abgleich je Echo hielt Home Assistant beim Start auf.
