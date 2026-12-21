---
schema: Entscheidung
schema_version: 1.0
number: "6"
title: Ordner und Dateien der Items
modules: [items, framework]
keywords: [Ordner, Datei, items, Import, Importzyklus]
---

**Frage:** Wie sind die Dateien unter python/items/ und python/framework/ aufgebaut?
**Entscheidung:** Je Item ein Ordner unter `python/items/`, darin ohne Unterordner Item, MemberKey, SaveLoadAdapter, Service, Api, Listener, Sync und Enums; Dateiname erst das Item, dann zwei Unterstriche und die Rolle (`item_sub_area__save_load_adapter.py`). Zwei eng verbundene Items teilen den Ordner des führenden (`ItemSubArea` in `python/items/area/`). Ein Sync liegt beim Item, dessen Daten er in HA angleicht. `python/framework/` hat je Basisklasse einen Ordner. Bausteine ohne Item liegen neben `python/items/`, benannt nach der Sache (`python/panel/`). Importe zwischen Item-Ordnern gehen auf das Untermodul; das `__init__.py` eines Item-Ordners exportiert nur die Datenebene (Item, MemberKey, Enums, SaveLoadAdapter).
**Grund:** Alle Dateien eines Items stehen beieinander; die Regeln für Importe verhindern Importzyklen (`settings` braucht `area` und `label`, beide brauchen `settings`). Einzelheiten: Class Scheme.md, 1.8.
