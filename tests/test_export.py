"""Tests for the external INI export."""

from __future__ import annotations

import configparser
import textwrap
from typing import TYPE_CHECKING, Any

from prism_steam_sync import config as config_mod
from prism_steam_sync.export import sync_ini_export

if TYPE_CHECKING:
    from pathlib import Path


def _make_config(monkeypatch: Any, tmp_path: Path) -> Any:
    monkeypatch.setattr(config_mod, "CONFIG_DIR", tmp_path / ".config")
    monkeypatch.setattr(config_mod, "CONFIG_FILE", tmp_path / ".config" / "config.ini")
    (tmp_path / ".config").mkdir(parents=True, exist_ok=True)
    (tmp_path / ".config" / "config.ini").write_text(
        textwrap.dedent(
            f"""\
            [prism]
            instances_dir = {tmp_path}/instances
            [steam]
            steam_dir = {tmp_path}/steam
            [banners]
            enabled = false
            [export]
            enabled = true
            ini_path = {tmp_path}/games/games.ini
            icon = prism-{{dir}}
            """
        )
    )
    return config_mod.load_config()


def _instance(tmp_path: Path, dirname: str) -> tuple[str, Path]:
    instance = tmp_path / "instances" / dirname
    instance.mkdir(parents=True, exist_ok=True)
    return (dirname.title(), instance)


def test_export_writes_sections_and_preserves_foreign(
    monkeypatch: Any, tmp_path: Path
) -> None:
    config = _make_config(monkeypatch, tmp_path)
    ini_path = tmp_path / "games" / "games.ini"
    ini_path.parent.mkdir(parents=True)
    ini_path.write_text(
        textwrap.dedent(
            f"""\
            [other]
            key = value
            [game: Old]
            install_path = {tmp_path}/instances/old
            icon = prism-old
            """
        )
    )

    instances = [
        _instance(tmp_path, "alpha"),
        _instance(tmp_path, "beta"),
    ]
    sync_ini_export(config, instances)

    parser = configparser.ConfigParser(interpolation=None)
    parser.read(ini_path)
    assert parser.sections() == [
        "other",
        "game: Minecraft Alpha",
        "game: Minecraft Beta",
    ]
    assert parser.get("game: Minecraft Alpha", "install_path") == str(
        tmp_path / "instances" / "alpha"
    )
    assert parser.get("game: Minecraft Alpha", "icon") == "prism-alpha"
    assert parser.get("game: Minecraft Beta", "icon") == "prism-beta"
    assert parser.get("other", "key") == "value"


def test_export_disabled_leaves_file_alone(monkeypatch: Any, tmp_path: Path) -> None:
    config = _make_config(monkeypatch, tmp_path)
    config.set("export", "enabled", "false")
    ini_path = tmp_path / "games" / "games.ini"

    sync_ini_export(config, [])

    assert not ini_path.exists()


def test_export_enabled_without_path_warns(
    monkeypatch: Any, tmp_path: Path, capsys: Any
) -> None:
    config = _make_config(monkeypatch, tmp_path)
    config.set("export", "ini_path", "")

    sync_ini_export(config, [])

    assert "ini_path not set" in capsys.readouterr().out


def test_export_removes_stale_managed_sections(
    monkeypatch: Any, tmp_path: Path
) -> None:
    config = _make_config(monkeypatch, tmp_path)
    ini_path = tmp_path / "games" / "games.ini"
    ini_path.parent.mkdir(parents=True)

    sync_ini_export(config, [_instance(tmp_path, "alpha")])
    # second sync with no instances must drop the managed section
    sync_ini_export(config, [])

    parser = configparser.ConfigParser(interpolation=None)
    parser.read(ini_path)
    assert parser.sections() == []


def test_export_removes_stale_section_through_symlink(
    monkeypatch: Any, tmp_path: Path
) -> None:
    config = _make_config(monkeypatch, tmp_path)
    real_instances = tmp_path / "real" / "instances"
    real_instances.mkdir(parents=True)
    link_instances = tmp_path / "instances"
    link_instances.symlink_to(real_instances)
    ini_path = tmp_path / "games" / "games.ini"
    ini_path.parent.mkdir(parents=True)
    ini_path.write_text(
        textwrap.dedent(
            f"""\
            [game: Gone]
            install_path = {real_instances}/gone
            icon = prism-gone
            """
        )
    )

    sync_ini_export(config, [])

    parser = configparser.ConfigParser(interpolation=None)
    parser.read(ini_path)
    assert parser.sections() == []
