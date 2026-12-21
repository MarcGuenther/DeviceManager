"""Fehlerklassen (Class Scheme.md, 1.10)."""

from .error import Error
from .error_not_found import ErrorNotFound
from .error_relation import ErrorRelation
from .error_rule import ErrorRule
from .error_source import ErrorSource

__all__ = ["Error",
           "ErrorNotFound",
           "ErrorRelation",
           "ErrorRule",
           "ErrorSource"]
