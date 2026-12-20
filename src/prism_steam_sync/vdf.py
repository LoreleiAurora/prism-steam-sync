"""Parse and write Valve's binary VDF format used by shortcuts.vdf."""

from __future__ import annotations

import os
import struct
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

_INT32_MIN = -(2**31)
_INT32_MAX = 2**31 - 1
_UINT32_MAX = 2**32 - 1
_UINT64_MAX = 2**64 - 1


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
                if key == "appid":
                    int_value = struct.unpack_from("<I", data, pos)[0]
                else:
                    int_value = struct.unpack_from("<i", data, pos)[0]
                pos += 4
                result[key] = int_value
            elif btype == 0x03:
                pos += 1
                key, pos = read_str(pos)
                if key == "appid":
                    # Steam writes the app id as a 64-bit value with type 0x03
                    uint64_value = struct.unpack_from("<q", data, pos)[0]
                    pos += 8
                    result[key] = uint64_value
                else:
                    float_value = struct.unpack_from("<f", data, pos)[0]
                    pos += 4
                    result[key] = float_value
            elif btype == 0x07:
                pos += 1
                key, pos = read_str(pos)
                uint64_value = struct.unpack_from("<Q", data, pos)[0]
                pos += 8
                result[key] = uint64_value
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
        elif isinstance(value, float):
            out.append(0x03)
            out.extend(key_bytes)
            out.extend(struct.pack("<f", value))
        elif isinstance(value, int):
            if _INT32_MIN <= value <= _INT32_MAX:
                out.append(0x02)
                out.extend(key_bytes)
                out.extend(struct.pack("<i", value))
            elif 0 <= value <= _UINT32_MAX:
                # App ids are 32-bit values with the high bit set. Type 0x02
                # is what Steam expects here; the high bit reads back unsigned.
                out.append(0x02)
                out.extend(key_bytes)
                out.extend(struct.pack("<I", value))
            elif 0 <= value <= _UINT64_MAX:
                out.append(0x07)
                out.extend(key_bytes)
                out.extend(struct.pack("<Q", value))
            else:
                raise ValueError(f"integer out of range for binary VDF: {value}")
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
