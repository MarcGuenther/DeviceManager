"""Panel-Befehle für die Einstellungen (Class Scheme.md, 2.2, 3.10)."""

from typing import Final

from ...framework.api import Api, Connection, Msg, command
from ...framework.converter import CONVERTER_JSON_BOOL, CONVERTER_JSON_STR_NULLABLE, JsonValueType
from .item_settings import ItemSettings
from .item_settings__enum_subarea_mode import CONVERTER_JSON_ENUM_SUBAREA_MODE
from .item_settings__member_key import SettingsMemberKey
from .item_settings__service import ServiceSettings

_KEY: Final = SettingsMemberKey


class ApiSettings(Api):
    """``settings/preview`` und ``settings/save`` im heutigen Format.

    Die Werte stehen unter ``settings`` mit denselben Schlüsseln wie in der
    Datei; ``save`` antwortet mit allen Einstellungen. Die Schemas sind
    vorerst einfache Dictionaries; bei der Anmeldung in HA werden sie zu
    ``SETTINGS_SCHEMA``.
    """

    def __init__(self, *,
                 service_settings: ServiceSettings) -> None:
        self._service_settings: Final[ServiceSettings] = service_settings

    @command("settings/preview", {"settings": dict})
    async def preview(self,
                      connection: Connection,
                      msg: Msg) -> None:
        """Antwort: ``{"changes": [...]}`` (Hinweistexte für den Dialog)."""
        async def call() -> JsonValueType:
            changes: list[JsonValueType] = list(self._service_settings.preview(msg["settings"]))
            return {"changes": changes}
        await self._answer(connection,
                           msg,
                           call)

    @command("settings/save", {"settings": dict})
    async def update(self,
                     connection: Connection,
                     msg: Msg) -> None:
        """Antwort: alle Einstellungen nach dem Speichern."""
        async def call() -> JsonValueType:
            return settings_json(await self._service_settings.update(msg["settings"]))
        await self._answer(connection,
                           msg,
                           call)


def settings_json(settings: ItemSettings) -> JsonValueType:
    """Alle Einstellungen im heutigen Format (auch für ``ServicePanel``)."""
    return {_KEY.SUBAREA_MODE.name: CONVERTER_JSON_ENUM_SUBAREA_MODE.to_json(settings.get(_KEY.SUBAREA_MODE)),
            _KEY.SUBAREA_COLOR.name: CONVERTER_JSON_STR_NULLABLE.to_json(settings.get(_KEY.SUBAREA_COLOR)),
            _KEY.PERSON_LABELS.name: CONVERTER_JSON_BOOL.to_json(settings.get(_KEY.PERSON_LABELS)),
            _KEY.CATEGORY_LABELS.name: CONVERTER_JSON_BOOL.to_json(settings.get(_KEY.CATEGORY_LABELS)),
            _KEY.CATEGORY_COLOR.name: CONVERTER_JSON_STR_NULLABLE.to_json(settings.get(_KEY.CATEGORY_COLOR)),
            _KEY.SHOW_COUNTS.name: CONVERTER_JSON_BOOL.to_json(settings.get(_KEY.SHOW_COUNTS))}
