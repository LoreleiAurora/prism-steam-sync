"""Tests for config loading and accessors."""

from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any

from prism_steam_sync import config


def _use_tmp_config(monkeypatch: Any, tmp_path: Any) -> None:
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.ini")


def test_load_config_creates_defaults(monkeypatch: Any, tmp_path: Any) -> None:
    _use_tmp_config(monkeypatch, tmp_path)

    loaded = config.load_config()

    assert (tmp_path / "config.ini").is_file()
    assert loaded.get("prism", "launch_executable") == "/usr/bin/prismlauncher"
    assert loaded.get("prism", "launch_arg") == "--launch"
    assert loaded.get("steam", "category") == "Minecraft"
    assert loaded.getboolean("banners", "enabled") is False
    assert loaded.getboolean("export", "enabled") is False


def test_load_config_keeps_existing_values(monkeypatch: Any, tmp_path: Any) -> None:
    _use_tmp_config(monkeypatch, tmp_path)
    (tmp_path / "config.ini").write_text(
        textwrap.dedent(
            """\
            [prism]
            instances_dir = /tmp/prism-instances
            launch_executable = /usr/local/bin/prismlauncher
            [steam]
            steam_dir = /tmp/steam
            category = Modded Minecraft
            [banners]
            enabled = true
            background = #1a1a2e
            padding = 0.2
            [export]
            enabled = true
            ini_path = /tmp/export.ini
            icon = mc-{dir}
            """
        )
    )

    loaded = config.load_config()

    # existing values survive, missing keys get filled
    assert loaded.get("prism", "launch_arg") == "--launch"
    assert loaded.get("steam", "category") == "Modded Minecraft"
    assert loaded.getboolean("banners", "enabled") is True
    assert loaded.getfloat("banners", "padding") == 0.2
    assert loaded.get("export", "icon") == "mc-{dir}"


def test_accessors_expanduser(monkeypatch: Any, tmp_path: Any) -> None:
    _use_tmp_config(monkeypatch, tmp_path)
    (tmp_path / "config.ini").write_text(
        textwrap.dedent(
            """\
            [prism]
            instances_dir = ~/instances
            start_dir = ~
            [steam]
            steam_dir = ~/.steam/steam
            [export]
            ini_path =
            """
        )
    )
    loaded = config.load_config()

    assert config.get_instances_dir(loaded) == Path.home() / "instances"
    assert config.get_start_dir(loaded) == str(Path.home())
    assert config.get_steam_dir(loaded) == Path.home() / ".steam" / "steam"
    assert config.get_export_ini_path(loaded) is None


def test_save_config_roundtrip(monkeypatch: Any, tmp_path: Any) -> None:
    _use_tmp_config(monkeypatch, tmp_path)

    loaded = config.load_config()
    loaded.set("steam", "category", "Custom")
    config.save_config(loaded)

    reloaded = config.load_config()
    assert reloaded.get("steam", "category") == "Custom"
