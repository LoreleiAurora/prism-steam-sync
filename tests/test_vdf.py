"""Tests for binary VDF parsing and serialization."""

from __future__ import annotations

from typing import Any

import pytest

from prism_steam_sync.vdf import (
    parse_binary_vdf,
    serialize_binary_vdf,
    write_binary_vdf,
)


def test_parse_minimal_binary_vdf() -> None:
    # Minimal binary VDF: {"shortcuts": {"0": {"AppName": "Test"}}}
    data = b"\x00shortcuts\x00\x000\x00\x01AppName\x00Test\x00\x08\x08"
    result = parse_binary_vdf(data)
    assert result["shortcuts"]["0"]["AppName"] == "Test"


def test_parse_binary_vdf_empty() -> None:
    assert parse_binary_vdf(b"") == {}


def test_parse_binary_vdf_unknown_type() -> None:
    assert parse_binary_vdf(b"\x09") == {}


def test_parse_binary_vdf_missing_terminator_raises() -> None:
    with pytest.raises(ValueError):
        parse_binary_vdf(b"\x01key-without-value")


def test_serialize_roundtrip_full_shortcut() -> None:
    original: dict[str, Any] = {
        "shortcuts": {
            "0": {
                "appid": 2147483649,
                "AppName": "Test",
                "Exe": '"/usr/bin/prismlauncher"',
                "StartDir": "/home/user",
                "icon": "",
                "ShortcutPath": "",
                "LaunchOptions": '--launch "Test"',
                "IsHidden": 0,
                "AllowDesktopConfig": 1,
                "AllowOverlay": 1,
                "openvr": 0,
                "Devkit": 0,
                "DevkitGameID": "",
                "LastPlayTime": 0,
                "tags": {"0": "Minecraft"},
            }
        }
    }
    decoded = parse_binary_vdf(serialize_binary_vdf(original))
    assert decoded == original


def test_serialize_roundtrip_empty() -> None:
    assert serialize_binary_vdf({}) == b"\x08"
    assert parse_binary_vdf(serialize_binary_vdf({})) == {}


def test_serialize_roundtrip_nested() -> None:
    original: dict[str, Any] = {"a": {"b": {"c": "hello"}}}
    decoded = parse_binary_vdf(serialize_binary_vdf(original))
    assert decoded == original


def test_serialize_negative_int32() -> None:
    original: dict[str, Any] = {"n": -1}
    decoded = parse_binary_vdf(serialize_binary_vdf(original))
    assert decoded == original


def test_serialize_int64_roundtrip() -> None:
    big = 2**40
    encoded = serialize_binary_vdf({"n": big})
    assert encoded.startswith(b"\x03n\x00")
    decoded = parse_binary_vdf(encoded)
    assert decoded == {"n": big}


def test_serialize_rejects_unsupported_type() -> None:
    with pytest.raises(TypeError):
        serialize_binary_vdf({"n": ["list"]})


def test_write_binary_vdf_is_atomic(tmp_path: Any) -> None:
    path = tmp_path / "shortcuts.vdf"
    write_binary_vdf(path, {"a": "b"})
    assert parse_binary_vdf(path.read_bytes()) == {"a": "b"}
    assert not (tmp_path / "shortcuts.vdf.tmp").exists()
