---
schema: Entscheidung
schema_version: 1.1
number: "10"
title: Rahmen um jede ändernde Methode
modules: [framework, items]
keywords: [Rahmen, Work, Execute-Around, Getter]
---

**Frage:** Wie laufen Lock, Syncs und Event bei einer Änderung ab?

**Entscheidung:** Die Basisklasse `Service` legt um jede ändernde Methode den Rahmen (`_run()`): Lock holen, Work, alle Syncs, Event `device_manager_updated`, Lock freigeben. Die abgeleitete Klasse liefert nur die Work. Getter laufen nie über den Rahmen. Ereignis-Handler laufen über `_run_if_changed` und lassen Syncs und Event aus, wenn die Work nichts geändert hat.

**Grund:** Kein Service kann Lock, Syncs oder Event vergessen oder falsch ordnen; ein Event aus einem Getter würde das Panel in eine Schleife schicken.

**Geändert, weil:** Manche fremde Änderungen brauchen die Syncs, obwohl die Work selbst nichts ändert; maßgeblich ist, ob ein Abgleich nötig ist.

**Auswirkungen:** Keine am Code, er arbeitet schon so.

**Ersetzt durch:** [E37](../0037-rahmen-mit-abgleich-nur-wenn-noetig.md)
