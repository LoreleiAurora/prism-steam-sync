"""Parse and write Valve's binary VDF format used by shortcuts.vdf."""

from __future__ import annotations

import os
import struct
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

_INT32_MIN = -(2**31)
_INT32_MAX = 2**31 - 1


def parse_binary_vdf(data: bytes) -> dict[str, Any]:
    """Parse binary VDF format used by shortcuts.vdf."""

    def read_str(pos: int) -> tuple[str, int]:
        end = data.index(b"\x00", pos)
        return data[pos:end].decode("utf-8", "replace"), end + 1

    def parse_map(pos: int) -> tuple[dict[str, Any], int]:
        result: dict[str, Any] = {}
        while pos < len(data):
            btype = data[pos]
            if btype == 0x08:
                return result, pos + 1
            elif btype == 0x00:
                pos += 1
                key, pos = read_str(pos)
                dict_value, pos = parse_map(pos)
                result[key] = dict_value
            elif btype == 0x01:
                pos += 1
                key, pos = read_str(pos)
                str_value, pos = read_str(pos)
                result[key] = str_value
            elif btype == 0x02:
                pos += 1
                key, pos = read_str(pos)
                int_value = struct.unpack_from("<i", data, pos)[0]
                pos += 4
                result[key] = int_value
            elif btype == 0x03:
                pos += 1
                key, pos = read_str(pos)
                long_value = struct.unpack_from("<q", data, pos)[0]
                pos += 8
                result[key] = long_value
            else:
                break
        return result, pos

    root, _ = parse_map(0)
    return root


def serialize_binary_vdf(d: dict[str, Any]) -> bytes:
    """Serialize a nested dict into binary VDF bytes."""

    def encode(key: str, value: Any, out: bytearray) -> None:
        key_bytes = key.encode("utf-8") + b"\x00"
        if isinstance(value, dict):
            out.append(0x00)
            out.extend(key_bytes)
            out.extend(serialize_binary_vdf(value))
        elif isinstance(value, str):
            out.append(0x01)
            out.extend(key_bytes)
            out.extend(value.encode("utf-8") + b"\x00")
        elif isinstance(value, int):
            if _INT32_MIN <= value <= _INT32_MAX:
                out.append(0x02)
                out.extend(key_bytes)
                out.extend(struct.pack("<i", value))
            else:
                out.append(0x03)
                out.extend(key_bytes)
                out.extend(struct.pack("<q", value))
        else:
            raise TypeError(f"cannot serialize {type(value).__name__} into binary VDF")

    out = bytearray()
    for key, value in d.items():
        encode(key, value, out)
    out.append(0x08)
    return bytes(out)


def write_binary_vdf(path: Path, data: dict[str, Any]) -> None:
    """Write binary VDF atomically (tmp file + rename)."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(serialize_binary_vdf(data))
    os.replace(tmp, path)
