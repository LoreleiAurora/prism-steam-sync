"""Tests for binary VDF parsing and serialization."""

from __future__ import annotations

import struct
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


def test_serialize_uint64_roundtrip() -> None:
    big = 2**40
    encoded = serialize_binary_vdf({"n": big})
    assert encoded.startswith(b"\x07n\x00")
    decoded = parse_binary_vdf(encoded)
    assert decoded == {"n": big}


def test_serialize_appid_uses_uint32() -> None:
    encoded = serialize_binary_vdf({"appid": 3484830243})
    assert encoded == b"\x02appid\x00\x23\x4a\xb6\xcf\x08"
    assert parse_binary_vdf(encoded) == {"appid": 3484830243}


def test_serialize_float32_roundtrip() -> None:
    encoded = serialize_binary_vdf({"n": 1.5})
    assert encoded.startswith(b"\x03n\x00")
    assert parse_binary_vdf(encoded) == {"n": 1.5}


def test_parse_steam_appid_int64(tmp_path: Any) -> None:
    # Steam writes appid with type 0x03 and an 8-byte value
    data = (
        b"\x00s\x00"
        b"\x000\x00"
        b"\x03appid\x00" + struct.pack("<q", 3484830243) + b"\x08\x08\x08\x08"
    )
    parsed = parse_binary_vdf(data)
    assert parsed["s"]["0"]["appid"] == 3484830243


def test_serialize_rejects_unsupported_type() -> None:
    with pytest.raises(TypeError):
        serialize_binary_vdf({"n": ["list"]})


def test_write_binary_vdf_is_atomic(tmp_path: Any) -> None:
    path = tmp_path / "shortcuts.vdf"
    write_binary_vdf(path, {"a": "b"})
    assert parse_binary_vdf(path.read_bytes()) == {"a": "b"}
    assert not (tmp_path / "shortcuts.vdf.tmp").exists()
