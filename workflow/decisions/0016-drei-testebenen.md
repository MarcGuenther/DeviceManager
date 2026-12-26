---
schema: Entscheidung
schema_version: 1.1
number: "16"
title: Drei Testebenen
modules: [general]
keywords: [Test, Testebene, pytest, check.ps1]
---

**Frage:** Wie wird getestet?

**Entscheidung:** Ebene 1 ohne HA (Items, Member, Converter, Infos, `MigrationVersion2` mit Beispieldateien), Ebene 2 mit Test-SaveLoadAdaptern per Injection (Services, Syncs, Rahmen), Ebene 3 mit echtem HA (`pytest-homeassistant-custom-component`), erst unter WSL oder auf GitHub. Zeit kommt als Parameter. Das Panel prüft `node --test` an den Mixins auf einer leeren Klasse, Aussehen und Ziehen bleiben im Browser. `tests/` spiegelt das Paket; jede Regel eines Items hat mindestens einen Test, keine feste Quote.

**Grund:** Startpunkt nach den Modultests des Workflows (E4 des Workflows), am ersten Item überprüft; Ebene 3 geht unter Windows nicht.
