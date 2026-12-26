---
schema: Entscheidung
schema_version: 1.1
number: "4"
title: Verweise enden auf _id
modules: [general]
keywords: [Namen, Verweis, _id, _ids]
---

**Frage:** Wie heißen Eigenschaften, die auf ein anderes Item verweisen?

**Entscheidung:** Sie enden auf `_id`, davor das Item (`category_id`, `sub_area_id`); Listen auf `_ids` mit dem Item in der Einzahl (`label_ids`). Die eigene ID heißt nur `id`.

**Grund:** Dieselbe Schreibweise wie in Home Assistant (`area_id`, `device_id`), so passen die Namen zusammen.

**Verworfen:** Präfix `id_…` (ausprobiert und verworfen).
