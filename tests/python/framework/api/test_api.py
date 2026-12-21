"""Tests für Api, Connection und command (Class Scheme.md, 3.10)."""

import pytest

from custom_components.device_manager.python.framework.api import Api, Msg, Optional, api_commands, command
from custom_components.device_manager.python.framework.converter import JsonValueType
from custom_components.device_manager.python.framework.error import ErrorNotFound


class ConnectionTest:
    """Test-Verbindung: erfüllt das Protocol ``Connection`` strukturell."""

    def __init__(self) -> None:
        self.results: list[tuple[int, JsonValueType]] = []
        self.errors: list[tuple[int, str, str]] = []

    def send_result(self,
                    msg_id: int,
                    result: JsonValueType) -> None:
        self.results.append((msg_id, result))

    def send_error(self,
                   msg_id: int,
                   code: str,
                   message: str) -> None:
        self.errors.append((msg_id, code, message))


class ApiSample(Api):
    """Test-Api mit einem Befehl."""

    @command("sample/echo", {"text": str})
    async def echo(self,
                   connection: ConnectionTest,
                   msg: Msg) -> None:
        async def call() -> JsonValueType:
            if msg["text"] == "":
                raise ErrorNotFound(code="not_found",
                                    message="leer")
            if msg["text"] == "crash":
                raise RuntimeError("Programmfehler")
            return msg["text"]  # type: ignore[no-any-return]
        await self._answer(connection,
                           msg,
                           call)


async def test_answer_sends_result_on_success() -> None:
    connection = ConnectionTest()
    await ApiSample().echo(connection, {"id": 7, "text": "hallo"})
    assert connection.results == [(7, "hallo")]
    assert not connection.errors


async def test_answer_sends_error_code_and_text() -> None:
    connection = ConnectionTest()
    await ApiSample().echo(connection, {"id": 8, "text": ""})
    assert connection.errors == [(8, "not_found", "leer")]
    assert not connection.results


async def test_answer_does_not_catch_program_errors() -> None:
    with pytest.raises(RuntimeError):
        await ApiSample().echo(ConnectionTest(), {"id": 9, "text": "crash"})


def test_command_marks_method_with_name_and_schema() -> None:
    assert api_commands(ApiSample) == [("sample/echo", {"text": str}, "echo")]


def test_optional_keys_compare_by_name() -> None:
    schema = {"id": str, Optional("text"): str | None}
    assert Optional("text") in schema
    assert "text" not in schema
