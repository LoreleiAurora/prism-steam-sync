"""Tests for the doctor command."""

from __future__ import annotations

from typing import Any

import pytest

from prism_steam_sync import commands


def test_doctor_reports_missing_inotifywait(
    monkeypatch: Any, tmp_path: Any, capsys: Any
) -> None:
    monkeypatch.setattr(commands, "CONFIG_FILE", tmp_path / "config.ini")
    monkeypatch.setattr(commands.shutil, "which", lambda name: None)

    with pytest.raises(SystemExit) as exc:
        commands.cmd_doctor()

    assert exc.value.code == 1
    out = capsys.readouterr().out
    assert "✗ inotifywait (REQUIRED)" in out
