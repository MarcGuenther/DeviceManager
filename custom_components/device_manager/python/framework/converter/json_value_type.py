"""JSON-Wert für unsere Datei.
Gleich aufgebaut wie ``homeassistant.util.json.JsonValueType``, damit das
Framework und seine Tests ohne Home Assistant laufen (HA lässt sich unter
Windows nicht installieren). Beim Veröffentlichen wird diese Datei zu (E17):
    from homeassistant.util.json import JsonValueType
Alle anderen Dateien importieren ``JsonValueType`` nur von hier.
"""

type JsonValueType = dict[str, JsonValueType] | list[JsonValueType] | str | int | float | bool | None
