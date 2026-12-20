"""Tests for Prism instance discovery."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from prism_steam_sync.instances import (
    discover_instances,
    find_instance_icon,
    find_library_icon,
    get_icon_key,
    get_instance_name,
)

if TYPE_CHECKING:
    from pathlib import Path


def _make_instance(base: Path, dirname: str, name: str | None) -> Path:
    instance = base / dirname
    instance.mkdir(parents=True)
    if name is not None:
        (instance / "instance.cfg").write_text(
            f"iconKey=default\nname={name}\ntotalTimePlayed=0\n"
        )
    return instance


def test_get_instance_name(tmp_path: Path) -> None:
    instance = _make_instance(tmp_path, "foo", "My Pack")
    assert get_instance_name(instance) == "My Pack"


def test_get_instance_name_missing_cfg(tmp_path: Path) -> None:
    instance = tmp_path / "bar"
    instance.mkdir()
    assert get_instance_name(instance) is None


def test_get_instance_name_empty_value(tmp_path: Path) -> None:
    instance = _make_instance(tmp_path, "baz", "")
    assert get_instance_name(instance) is None


def test_discover_instances_sorted_and_skips_invalid(
    tmp_path: Path,
) -> None:
    _make_instance(tmp_path, "zeta", "Zeta Pack")
    _make_instance(tmp_path, "alpha", "Alpha Pack")
    _make_instance(tmp_path, "noname", None)
    (tmp_path / "plainfile.txt").write_text("not a dir")

    instances = discover_instances(tmp_path)

    assert [name for name, _ in instances] == ["Alpha Pack", "Zeta Pack"]
    for _, path in instances:
        assert path.is_absolute()


def test_discover_instances_missing_dir(tmp_path: Path) -> None:
    assert discover_instances(tmp_path / "nope") == []


def test_get_icon_key(tmp_path: Path) -> None:
    instance = tmp_path / "foo"
    instance.mkdir()
    (instance / "instance.cfg").write_text("iconKey=steve\nname=Foo\n")
    assert get_icon_key(instance) == "steve"

    bare = tmp_path / "bar"
    bare.mkdir()
    assert get_icon_key(bare) is None


def test_find_library_icon_picks_largest(tmp_path: Path) -> None:
    key_dir = tmp_path / "icons" / "steve"
    (key_dir / "64x64").mkdir(parents=True)
    (key_dir / "256x256").mkdir(parents=True)
    (key_dir / "64x64" / "icon.png").write_bytes(b"small")
    (key_dir / "256x256" / "icon.png").write_bytes(b"big")

    assert find_library_icon(tmp_path, "steve") == key_dir / "256x256" / "icon.png"


def test_find_library_icon_ignores_svg_only(tmp_path: Path) -> None:
    key_dir = tmp_path / "icons" / "steve"
    (key_dir / "scalable").mkdir(parents=True)
    (key_dir / "scalable" / "icon.svg").write_bytes(b"svg")

    assert find_library_icon(tmp_path, "steve") is None


def test_find_instance_icon_default_uses_app_icon(
    tmp_path: Path, monkeypatch: Any
) -> None:
    instance = tmp_path / "inst"
    instance.mkdir()
    (instance / "instance.cfg").write_text("iconKey=default\nname=Foo\n")
    (instance / "icon.png").write_bytes(b"local")
    app_icon = tmp_path / "app.png"
    app_icon.write_bytes(b"app")
    monkeypatch.setattr(
        "prism_steam_sync.instances.find_prism_app_icon", lambda: app_icon
    )

    assert find_instance_icon(instance) == app_icon


def test_find_instance_icon_custom_uses_library(tmp_path: Path) -> None:
    instance = tmp_path / "instances" / "inst"
    instance.mkdir(parents=True)
    (instance / "instance.cfg").write_text("iconKey=steve\nname=Foo\n")
    (instance / "icon.png").write_bytes(b"local")
    lib_icon = tmp_path / "instances" / "icons" / "steve" / "128x128"
    lib_icon.mkdir(parents=True)
    (lib_icon / "icon.png").write_bytes(b"lib")

    assert find_instance_icon(instance) == lib_icon / "icon.png"


def test_find_instance_icon_falls_back_to_icon_png(tmp_path: Path) -> None:
    instance = tmp_path / "inst"
    instance.mkdir()
    (instance / "instance.cfg").write_text("iconKey=steve\nname=Foo\n")
    (instance / "icon.png").write_bytes(b"local")

    assert find_instance_icon(instance) == instance / "icon.png"
