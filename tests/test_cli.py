"""Tests for CLI dispatch."""

from __future__ import annotations

from typing import Any

import pytest

from prism_steam_sync import cli


def _set_argv(monkeypatch: Any, argv: list[str]) -> None:
    monkeypatch.setattr(cli.sys, "argv", ["prism-steam-sync", *argv])


def test_help_prints_usage(monkeypatch: Any, capsys: Any) -> None:
    _set_argv(monkeypatch, ["help"])

    cli.main()

    out = capsys.readouterr().out
    assert "Usage: prism-steam-sync <command>" in out
    assert "watch" in out


def test_unknown_command_exits(monkeypatch: Any, capsys: Any) -> None:
    _set_argv(monkeypatch, ["bogus"])

    with pytest.raises(SystemExit) as exc:
        cli.main()

    assert exc.value.code == 1
    err = capsys.readouterr().err
    assert "Unknown command: bogus" in err


def test_dispatch(monkeypatch: Any) -> None:
    called: list[str] = []
    monkeypatch.setattr(cli, "cmd_watch", lambda: called.append("watch"))
    monkeypatch.setattr(cli, "cmd_sync", lambda: called.append("sync"))
    monkeypatch.setattr(cli, "cmd_doctor", lambda: called.append("doctor"))

    _set_argv(monkeypatch, ["sync"])
    cli.main()
    _set_argv(monkeypatch, ["doctor"])
    cli.main()
    _set_argv(monkeypatch, [])
    cli.main()

    assert called == ["sync", "doctor", "watch"]
