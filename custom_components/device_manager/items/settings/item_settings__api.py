"""Panel-Befehle für die Einstellungen (Class Scheme.md, 2.2, 3.10).
``settings/preview`` und ``settings/save`` im heutigen Format.
Die Werte stehen unter ``settings`` mit denselben Schlüsseln wie in der
Datei; ``save`` antwortet mit allen Einstellungen. Die Schemas sind
vorerst einfache Dictionaries; bei der Anmeldung in HA werden sie zu
``SETTINGS_SCHEMA``.
"""

from typing import Final

from ...framework.api import Api, Connection, Msg, command
from ...framework.converter import CONVERTER_JSON_BOOL, CONVERTER_JSON_STR_NULLABLE, JsonValueType
from .item_settings import ItemSettings
from .item_settings__enum_subarea_mode import CONVERTER_JSON_ENUM_SUBAREA_MODE
from .item_settings__member_key import SettingsMemberKey
from .item_settings__service import ServiceSettings


class ApiSettings(Api):
    """Panel-Befehle für die Einstellungen (Class Scheme.md, 2.2, 3.10)."""

    # new
    # region
    def __init__(self, *, service_settings: ServiceSettings) -> None:
        """``service_settings`` führt die Befehle aus."""
        self._service_settings: Final[ServiceSettings] = service_settings
    # endregion

    # methods
    # region
    @command("settings/preview", {"settings": dict})
    async def preview(self, connection: Connection, msg: Msg) -> None:
        """Folgen einer Änderung; Antwort: ``{"changes": [...]}`` (Hinweistexte für den Dialog)."""
        async def call() -> JsonValueType:
            changes: list[JsonValueType] = list(self._service_settings.preview(msg["settings"]))
            return {"changes": changes}
        await self._answer(connection, msg, call)

    @command("settings/save", {"settings": dict})
    async def update(self, connection: Connection, msg: Msg) -> None:
        """Einstellungen speichern; Antwort: alle Einstellungen danach."""
        async def call() -> JsonValueType:
            return settings_json(await self._service_settings.update(msg["settings"]))
        await self._answer(connection, msg, call)
    # endregion


def settings_json(settings: ItemSettings) -> JsonValueType:
    """Alle Einstellungen im heutigen Format."""
    subarea_mode = CONVERTER_JSON_ENUM_SUBAREA_MODE.to_json(settings.get(SettingsMemberKey.SUBAREA_MODE))
    subarea_color = CONVERTER_JSON_STR_NULLABLE.to_json(settings.get(SettingsMemberKey.SUBAREA_COLOR))
    person_labels = CONVERTER_JSON_BOOL.to_json(settings.get(SettingsMemberKey.PERSON_LABELS))
    category_labels = CONVERTER_JSON_BOOL.to_json(settings.get(SettingsMemberKey.CATEGORY_LABELS))
    category_color = CONVERTER_JSON_STR_NULLABLE.to_json(settings.get(SettingsMemberKey.CATEGORY_COLOR))
    show_counts = CONVERTER_JSON_BOOL.to_json(settings.get(SettingsMemberKey.SHOW_COUNTS))
    return {SettingsMemberKey.SUBAREA_MODE.name: subarea_mode,
            SettingsMemberKey.SUBAREA_COLOR.name: subarea_color,
            SettingsMemberKey.PERSON_LABELS.name: person_labels,
            SettingsMemberKey.CATEGORY_LABELS.name: category_labels,
            SettingsMemberKey.CATEGORY_COLOR.name: category_color,
            SettingsMemberKey.SHOW_COUNTS.name: show_counts}
