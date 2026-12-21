"""Tests für die Info-Klassen (Class Scheme.md, 3.5)."""

from custom_components.device_manager.python.items.info import Info, InfoIntegration, InfoOverridden, InfoOwn


def test_own_set_value_stays_own() -> None:
    assert InfoOwn("Eigenbau").set_value("Neu") == InfoOwn("Neu")


def test_own_cannot_reset() -> None:
    info = InfoOwn("Eigenbau")
    assert not info.can_reset
    assert info.reset() is info


def test_integration_set_value_overrides() -> None:
    result = InfoIntegration("Philips").set_value("Signify")
    assert result == InfoOverridden("Signify",
                                    original="Philips")


def test_integration_cannot_reset() -> None:
    info = InfoIntegration("Philips")
    assert not info.can_reset
    assert info.reset() is info


def test_overridden_set_value_keeps_original() -> None:
    info = InfoOverridden("Signify",
                          original="Philips")
    assert info.set_value(None) == InfoOverridden(None,
                                                  original="Philips")


def test_overridden_reset_returns_integration() -> None:
    info = InfoOverridden("Signify",
                          original="Philips")
    assert info.can_reset
    assert info.reset() == InfoIntegration("Philips")


def test_overridden_accept_external_replaces_original() -> None:
    info = InfoOverridden("Signify",
                          original="Philips")
    assert info.accept_external("Philips 2") == InfoOverridden("Signify",
                                                               original="Philips 2")


def test_overridden_accept_external_own_change_keeps_object() -> None:
    info = InfoOverridden("Signify",
                          original="Philips")
    assert info.accept_external("Signify") is info


def test_equal_only_with_same_class() -> None:
    own: Info = InfoOwn("x")
    assert own != InfoIntegration("x")
