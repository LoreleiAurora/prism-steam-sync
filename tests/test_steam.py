"""Tests for Steam shortcuts sync."""

from __future__ import annotations

import textwrap
from typing import TYPE_CHECKING, Any

from prism_steam_sync import config as config_mod
from prism_steam_sync import steam
from prism_steam_sync.vdf import parse_binary_vdf, write_binary_vdf

if TYPE_CHECKING:
    from pathlib import Path


def _make_config(monkeypatch: Any, tmp_path: Path) -> Any:
    """Create a complete config file pointing at fake dirs in tmp_path."""
    monkeypatch.setattr(config_mod, "CONFIG_DIR", tmp_path / ".config")
    monkeypatch.setattr(config_mod, "CONFIG_FILE", tmp_path / ".config" / "config.ini")
    (tmp_path / ".config").mkdir(parents=True, exist_ok=True)
    (tmp_path / ".config" / "config.ini").write_text(
        textwrap.dedent(
            f"""\
            [prism]
            instances_dir = {tmp_path}/instances
            launch_executable = /usr/bin/prismlauncher
            launch_arg = --launch
            start_dir = {tmp_path}
            icon_strategy = instance
            icon_fallback = {tmp_path}/fallback.png
            [steam]
            steam_dir = {tmp_path}/steam
            category = Minecraft
            [banners]
            enabled = false
            background = blur
            padding = 0.15
            [export]
            enabled = false
            ini_path =
            icon = prism-{{dir}}
            """
        )
    )
    return config_mod.load_config()


def _fake_steam_user(tmp_path: Path) -> Path:
    user = tmp_path / "steam" / "userdata" / "12345678"
    user.mkdir(parents=True)
    return user


def test_generate_appid_deterministic_with_high_bit() -> None:
    a = steam.generate_appid("/usr/bin/prismlauncher", "Test")
    b = steam.generate_appid("/usr/bin/prismlauncher", "Test")
    assert a == b
    assert a & 0x80000000


def test_find_userdata_dirs_only_numeric(monkeypatch: Any, tmp_path: Path) -> None:
    config = _make_config(monkeypatch, tmp_path)
    userdata = tmp_path / "steam" / "userdata"
    (userdata / "12345678").mkdir(parents=True)
    (userdata / "notnumeric").mkdir()
    (userdata / "file.txt").write_text("x")

    dirs = steam.find_userdata_dirs(config)
    assert [d.name for d in dirs] == ["12345678"]


def test_find_and_ensure_shortcuts_files(monkeypatch: Any, tmp_path: Path) -> None:
    config = _make_config(monkeypatch, tmp_path)
    user = _fake_steam_user(tmp_path)

    assert steam.find_shortcuts_files(config) == []

    ensured = steam.ensure_shortcuts_files(config)
    assert ensured == [user / "config" / "shortcuts.vdf"]
    assert (user / "config").is_dir()


def test_read_shortcuts_missing_and_empty(tmp_path: Path) -> None:
    assert steam.read_shortcuts(tmp_path / "nope.vdf") == {}
    empty = tmp_path / "empty.vdf"
    empty.write_bytes(b"")
    assert steam.read_shortcuts(empty) == {}


def test_resolve_icon_strategies(monkeypatch: Any, tmp_path: Path) -> None:
    config = _make_config(monkeypatch, tmp_path)
    instance = tmp_path / "instances" / "alpha"
    instance.mkdir(parents=True)
    icon = instance / "icon.png"
    fallback = tmp_path / "fallback.png"
    from prism_steam_sync import instances as instances_mod

    monkeypatch.setattr(instances_mod, "find_prism_app_icon", lambda: None)

    # strategy "instance": empty until icon.png exists
    assert steam.resolve_icon(config, instance) == ""
    icon.write_bytes(b"png")
    assert steam.resolve_icon(config, instance) == str(icon)

    # strategy "fallback": falls back only when icon.png is missing
    fallback.write_bytes(b"png")
    config.set("prism", "icon_strategy", "fallback")
    assert steam.resolve_icon(config, instance) == str(icon)
    icon.unlink()
    assert steam.resolve_icon(config, instance) == str(fallback)

    # strategy "none": never resolves
    config.set("prism", "icon_strategy", "none")
    assert steam.resolve_icon(config, instance) == ""


def test_build_shortcut(monkeypatch: Any, tmp_path: Path) -> None:
    config = _make_config(monkeypatch, tmp_path)
    instance = tmp_path / "instances" / "alpha"
    instance.mkdir(parents=True)
    (instance / "icon.png").write_bytes(b"png")

    entry = steam.build_shortcut(config, "Alpha", instance)

    assert entry["AppName"] == "Minecraft Alpha"
    assert entry["Exe"] == '"/usr/bin/prismlauncher"'
    assert entry["LaunchOptions"] == '--launch "Alpha"'
    assert entry["StartDir"] == str(tmp_path)
    assert entry["icon"] == str(instance / "icon.png")
    assert entry["tags"] == {"0": "Minecraft"}
    assert entry["appid"] == steam.generate_appid(
        "/usr/bin/prismlauncher", "Minecraft Alpha"
    )


def test_sync_shortcuts_replaces_managed_and_is_idempotent(
    monkeypatch: Any, tmp_path: Path
) -> None:
    config = _make_config(monkeypatch, tmp_path)
    _fake_steam_user(tmp_path)
    from prism_steam_sync import instances as instances_mod

    monkeypatch.setattr(instances_mod, "find_prism_app_icon", lambda: None)
    shortcuts_path = (
        tmp_path / "steam" / "userdata" / "12345678" / "config" / "shortcuts.vdf"
    )
    shortcuts_path.parent.mkdir(parents=True)

    foreign = {
        "appid": 12345,
        "AppName": "Foreign Game",
        "Exe": '"/usr/bin/other"',
        "tags": {"0": "Other"},
    }
    managed_stale = {
        "appid": steam.generate_appid("/usr/bin/prismlauncher", "Old"),
        "AppName": "Old",
        "Exe": '"/usr/bin/prismlauncher"',
        "tags": {"0": "Minecraft"},
    }
    write_binary_vdf(shortcuts_path, {"shortcuts": {"0": foreign, "1": managed_stale}})

    alpha = tmp_path / "instances" / "alpha"
    alpha.mkdir(parents=True)
    (alpha / "icon.png").write_bytes(b"png")
    beta = tmp_path / "instances" / "beta"
    beta.mkdir(parents=True)

    steam.sync_shortcuts(config, [("Alpha", alpha), ("Beta", beta)])

    data = parse_binary_vdf(shortcuts_path.read_bytes())
    shortcuts = data["shortcuts"]
    assert set(shortcuts.keys()) == {"0", "1", "2"}
    by_name = {e["AppName"]: e for e in shortcuts.values()}
    assert by_name["Foreign Game"]["Exe"] == '"/usr/bin/other"'
    assert by_name["Minecraft Alpha"]["icon"] == str(alpha / "icon.png")
    assert by_name["Minecraft Beta"]["icon"] == ""
    assert by_name["Minecraft Alpha"]["appid"] == steam.generate_appid(
        "/usr/bin/prismlauncher", "Minecraft Alpha"
    )
    assert "Old" not in by_name

    # second sync must not duplicate anything
    steam.sync_shortcuts(config, [("Alpha", alpha), ("Beta", beta)])
    data = parse_binary_vdf(shortcuts_path.read_bytes())
    assert len(data["shortcuts"]) == 3


def test_sync_shortcuts_without_userdata_warns(
    monkeypatch: Any, tmp_path: Path, capsys: Any
) -> None:
    config = _make_config(monkeypatch, tmp_path)

    steam.sync_shortcuts(config, [])

    out = capsys.readouterr().out
    assert "Warning: no Steam userdata directories" in out


def test_is_steam_running_false_when_tools_missing(
    monkeypatch: Any,
) -> None:
    def raise_not_found(*args: Any, **kwargs: Any) -> None:
        raise FileNotFoundError

    monkeypatch.setattr(steam.subprocess, "run", raise_not_found)
    assert steam.is_steam_running(None) is False  # type: ignore[arg-type]
