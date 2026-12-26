---
schema: Entscheidung
schema_version: 1.1
number: "26"
title: DeviceManager und Konstanten direkt im Sprachordner
modules: [framework, items, panel]
keywords: [Ordner, const.py, device_manager.py, Sprachordner, Composition Root]
---

**Frage:** Wo liegen `device_manager.py` und `const.py`, die zu keinem Modul gehören?

**Entscheidung:** Direkt in `python/`, neben `framework/`, `items/` und `panel/`, ohne eigenes Modul. Sie stehen in Ordner und Dateien, nicht in der Architektur.

**Grund:** `device_manager.py` braucht alle Module, `const.py` wird von allen gebraucht; so ist der Umbau am kleinsten.
