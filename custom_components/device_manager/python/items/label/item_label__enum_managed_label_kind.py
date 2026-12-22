"""Für wen der Device Manager ein Label pflegt.
Der Wert ist der String in unserer Datei.
"""

from enum import StrEnum
from typing import Final

from ...framework.converter import ConverterJsonEnum


class EnumManagedLabelKind(StrEnum):
    """Für wen der Device Manager ein Label pflegt."""

    # member
    # region
    PERSON = "person"
    """Personen-Label (Einstellung ``person_labels``)."""
    CATEGORY = "category"
    """Kategorie-Label (Einstellung ``category_labels`` und Häkchen an der Kategorie)."""
    SUB_AREA = "sub_area"
    """Unterbereichs-Label (Unterbereichs-Modus ``label``)."""
    # endregion


CONVERTER_JSON_ENUM_MANAGED_LABEL_KIND: Final = ConverterJsonEnum(EnumManagedLabelKind)
