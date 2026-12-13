"""Für wen der Device Manager ein Label pflegt (Class Scheme.md, 2.8)."""

from enum import StrEnum
from typing import Final

from ...framework.converter import ConverterJsonEnum


class EnumManagedLabelKind(StrEnum):
    """Der Wert ist der String in unserer Datei."""

    PERSON = "person"
    """Personen-Label (Einstellung ``person_labels``)."""
    CATEGORY = "category"
    """Kategorie-Label (Einstellung ``category_labels`` und Häkchen an der Kategorie)."""
    SUB_AREA = "sub_area"
    """Unterbereichs-Label (Unterbereichs-Modus ``label``)."""


CONVERTER_JSON_ENUM_MANAGED_LABEL_KIND: Final = ConverterJsonEnum(EnumManagedLabelKind)
