"""JSON-Wert für unsere Datei (Class Scheme.md, 3.7).

Gleich aufgebaut wie ``homeassistant.util.json.JsonValueType``, damit das
Framework und seine Tests ohne Home Assistant laufen (HA lässt sich unter
Windows nicht installieren). Beim Veröffentlichen wird diese Datei zu:

    from homeassistant.util.json import JsonValueType

Alle anderen Dateien importieren ``JsonValueType`` nur von hier.
"""

type JsonValueType = dict[str, JsonValueType] | list[JsonValueType] | str | int | float | bool | None
