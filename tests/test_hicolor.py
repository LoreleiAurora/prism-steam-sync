"""Tests for hicolor icon installation."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import pytest

from prism_steam_sync import config as config_mod
from prism_steam_sync import instances as instances_mod
from prism_steam_sync.hicolor import sync_hicolor_icons


def _no_app_icon(monkeypatch: Any) -> None:
    """Keep machine-specific Prism icon lookup out of the tests."""
    monkeypatch.setattr(instances_mod, "find_prism_app_icon", lambda: None)


if TYPE_CHECKING:
    from pathlib import Path

PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDRfakepng"


def _make_config(
    monkeypatch: Any, tmp_path: Path, icon_fmt: str = "prism-{dir}"
) -> Any:
    monkeypatch.setattr(config_mod, "CONFIG_DIR", tmp_path / ".config")
    monkeypatch.setattr(config_mod, "CONFIG_FILE", tmp_path / ".config" / "config.ini")
    (tmp_path / ".config").mkdir(parents=True, exist_ok=True)
    (tmp_path / ".config" / "config.ini").write_text(
        "\n".join(
            [
                "[prism]",
                f"instances_dir = {tmp_path}/instances",
                "[steam]",
                f"steam_dir = {tmp_path}/steam",
                "[banners]",
                "enabled = false",
                "[export]",
                f"icon = {icon_fmt}",
                "[icons]",
                f"icons_dir = {tmp_path}/icons/hicolor",
            ]
        )
        + "\n"
    )
    return config_mod.load_config()


def _instance(tmp_path: Path, dirname: str, with_icon: bool = True) -> tuple[str, Path]:
    instance = tmp_path / "instances" / dirname
    instance.mkdir(parents=True, exist_ok=True)
    if with_icon:
        (instance / "icon.png").write_bytes(PNG_BYTES)
    return (dirname.title(), instance)


def _apps_dir(tmp_path: Path) -> Path:
    return tmp_path / "icons" / "hicolor" / "256x256" / "apps"


def test_installs_png_under_exported_name(monkeypatch: Any, tmp_path: Path) -> None:
    _no_app_icon(monkeypatch)
    config = _make_config(monkeypatch, tmp_path)
    sync_hicolor_icons(config, [_instance(tmp_path, "Skyblock")])

    dest = _apps_dir(tmp_path) / "prism-skyblock.png"
    assert dest.is_file()
    assert dest.read_bytes() == PNG_BYTES


def test_converts_non_png_with_pillow(monkeypatch: Any, tmp_path: Path) -> None:
    pytest.importorskip("PIL")
    _no_app_icon(monkeypatch)
    config = _make_config(monkeypatch, tmp_path)
    instance = tmp_path / "instances" / "jpg"
    instance.mkdir(parents=True)
    from PIL import Image

    Image.new("RGB", (64, 64), (255, 0, 0)).save(instance / "icon.png", "JPEG")

    sync_hicolor_icons(config, [("Jpg", instance)])

    dest = _apps_dir(tmp_path) / "prism-jpg.png"
    assert dest.is_file()
    assert dest.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_removes_stale_icons(monkeypatch: Any, tmp_path: Path) -> None:
    config = _make_config(monkeypatch, tmp_path)
    apps = _apps_dir(tmp_path)
    apps.mkdir(parents=True)
    (apps / "prism-old.png").write_bytes(PNG_BYTES)
    (apps / "other-icon.png").write_bytes(PNG_BYTES)

    sync_hicolor_icons(config, [])

    assert not (apps / "prism-old.png").exists()
    assert (apps / "other-icon.png").exists()


def test_no_icon_png_skips_install(monkeypatch: Any, tmp_path: Path) -> None:
    _no_app_icon(monkeypatch)
    config = _make_config(monkeypatch, tmp_path)
    sync_hicolor_icons(config, [_instance(tmp_path, "bare", with_icon=False)])

    assert not (_apps_dir(tmp_path) / "prism-bare.png").exists()


def test_custom_icon_fmt(monkeypatch: Any, tmp_path: Path) -> None:
    _no_app_icon(monkeypatch)
    config = _make_config(monkeypatch, tmp_path, icon_fmt="mc-{dir}")
    sync_hicolor_icons(config, [_instance(tmp_path, "Skyblock")])

    apps = _apps_dir(tmp_path)
    assert (apps / "mc-skyblock.png").is_file()
    # stale cleanup only touches icons sharing the configured prefix
    (apps / "prism-skyblock.png").write_bytes(PNG_BYTES)
    sync_hicolor_icons(config, [_instance(tmp_path, "Skyblock")])
    assert (apps / "prism-skyblock.png").exists()
