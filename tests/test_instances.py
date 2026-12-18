"""Tests for Prism instance discovery."""

from __future__ import annotations

from typing import TYPE_CHECKING

from prism_steam_sync.instances import discover_instances, get_instance_name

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
