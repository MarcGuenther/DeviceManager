---
schema: Entscheidung
schema_version: 1.1
number: "33"
title: Umbenennen und Löschen von Unterbereichen in Home Assistant übernehmen
modules: [items]
keywords: [Unterbereich, Umbenennen, Löschen, ha_name, Bereich]
---

**Frage:** Was geschieht, wenn der Bereich eines Unterbereichs in Home Assistant umbenannt oder gelöscht wird?

**Entscheidung:** Der Device Manager übernimmt es, statt es zurückzusetzen. Umbenannt: Der neue Name wird der Kurzname; fehlt im Modus mit Hauptbereich im Namen der Anfang „Hauptbereich · “, wird der Unterbereich zu einem normalen Bereich. Gelöscht: Der Unterbereich verschwindet. Wird ein Hauptbereich gelöscht, werden seine Unterbereiche mit eigenem HA-Bereich zu normalen Bereichen, die übrigen verschwinden. Fremde Änderungen erkennt er am zuletzt geschriebenen Namen (`ha_name`).

**Grund:** Wer einen Bereich in Home Assistant ändert, will das so (E18); der gespeicherte Name unterscheidet fremde von eigenen Änderungen auch nach einem Neustart.
