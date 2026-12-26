---
schema: Entscheidung
schema_version: 1.1
number: "17"
title: Eigener JsonValueType bis zur Veröffentlichung
modules: [framework]
keywords: [JsonValueType, Home Assistant, Veröffentlichung, Test]
---

**Frage:** Woher kommt der Typ für JSON-Werte?

**Entscheidung:** Vorerst aus `framework/converter/json_value_type.py`; alle importieren nur von dort. Beim Veröffentlichen wird auf `homeassistant.util.json.JsonValueType` umgestellt.

**Grund:** HA ist unter Windows nicht installierbar; die Umstellung ist die sauberere Endlösung, braucht dann aber Tests mit HA (WSL oder GitHub).
