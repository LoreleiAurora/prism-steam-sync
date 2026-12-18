"""Tests for grid banner generation."""

from __future__ import annotations

from typing import Any

import pytest

pytest.importorskip("PIL")

from PIL import Image

from prism_steam_sync.banners import (
    GRID_SIZES,
    generate_banner,
    grid_filenames,
    remove_stale_banners,
)


def test_grid_filenames() -> None:
    names = grid_filenames(2147483649)
    assert names[""] == "2147483649.png"
    assert names["p"] == "2147483649p.png"
    assert names["_hero"] == "2147483649_hero.png"
    assert names["_logo"] == "2147483649_logo.png"
    assert names["_icon"] == "2147483649_icon.png"
    assert set(names) == set(GRID_SIZES)


def _make_icon(path: Any, colour: tuple[int, int, int]) -> None:
    img = Image.new("RGB", (64, 64), colour)
    img.save(path, "PNG")


def test_generate_banner_all_slots(tmp_path: Any) -> None:
    icon = tmp_path / "icon.png"
    _make_icon(icon, (200, 30, 30))

    for slot, (width, height) in GRID_SIZES.items():
        dest = tmp_path / f"out{slot}.png"
        assert generate_banner(icon, dest, slot, "blur", 0.15)
        with Image.open(dest) as result:
            assert result.size == (width, height)


def test_generate_banner_hex_background(tmp_path: Any) -> None:
    icon = tmp_path / "icon.png"
    _make_icon(icon, (10, 10, 10))

    dest = tmp_path / "wide.png"
    assert generate_banner(icon, dest, "", "#1a1a2e", 0.15)
    with Image.open(dest) as result:
        assert result.size == (920, 430)


def test_generate_banner_unknown_slot(tmp_path: Any) -> None:
    icon = tmp_path / "icon.png"
    _make_icon(icon, (10, 10, 10))
    assert not generate_banner(icon, tmp_path / "x.png", "_bogus", "blur", 0.15)


def test_generate_banner_bad_icon(tmp_path: Any) -> None:
    icon = tmp_path / "icon.png"
    icon.write_bytes(b"not a png")
    assert not generate_banner(icon, tmp_path / "x.png", "", "blur", 0.15)


def test_remove_stale_banners(tmp_path: Any) -> None:
    managed = "2147483649.png"
    stale = ["3000000000.png", "3000000001p.png", "3221225472_hero.png"]
    foreign = ["notsteam.png", "notevenvdf.txt", "123.png"]
    for name in [managed, *stale, *foreign]:
        (tmp_path / name).write_bytes(b"x")

    removed = remove_stale_banners(tmp_path, {managed})

    assert removed == 3
    assert (tmp_path / managed).exists()
    for name in stale:
        assert not (tmp_path / name).exists()
    for name in foreign:
        assert (tmp_path / name).exists()
