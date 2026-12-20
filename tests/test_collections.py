"""Tests for Steam user-collections syncing."""

from __future__ import annotations

import configparser
import json
import re
from typing import TYPE_CHECKING, Any

from prism_steam_sync.collections import sync_user_collections
from prism_steam_sync.steam import generate_appid

if TYPE_CHECKING:
    from pathlib import Path


def _config(
    category: str = "Minecraft", prefix: str = "Minecraft "
) -> configparser.ConfigParser:
    config = configparser.ConfigParser(interpolation=None)
    config["steam"] = {"steam_dir": "/steam", "category": category}
    config["prism"] = {
        "launch_executable": "/usr/bin/prismlauncher",
        "name_prefix": prefix,
    }
    return config


def _localconfig(collections: str | None = None) -> str:
    block = ""
    if collections is not None:
        escaped = collections.replace('"', '\\"')
        block = f'\t\t"user-collections"\t\t"{escaped}"\n'
    return (
        '"UserLocalConfigStore"\n'
        "{\n"
        '\t"WebStorage"\n'
        "\t{\n"
        '\t\t"other"\t\t"{\\"a\\":1}"\n'
        f"{block}"
        "\t}\n"
        "}\n"
    )


def _write_user(tmp_path: Path, text: str) -> Path:
    user = tmp_path / "userdata" / "12345678"
    (user / "config").mkdir(parents=True, exist_ok=True)
    (user / "config" / "localconfig.vdf").write_text(text)
    return user


def _instances(tmp_path: Path) -> list[tuple[str, Path]]:
    alpha = tmp_path / "instances" / "alpha"
    alpha.mkdir(parents=True, exist_ok=True)
    beta = tmp_path / "instances" / "beta"
    beta.mkdir(parents=True, exist_ok=True)
    return [("Alpha", alpha), ("Beta", beta)]


def _read_localconfig_collections(path: Path) -> dict[str, Any]:
    text = path.read_text()
    match = re.search(r'"user-collections"\t\t"((?:[^"\\]|\\.)*)"', text)
    assert match is not None
    return json.loads(match.group(1).replace('\\"', '"'))


# ── localconfig.vdf ────────────────────────────────────────────


def test_localconfig_collections_added_in_order(tmp_path: Path) -> None:
    appid = generate_appid("/usr/bin/prismlauncher", "Minecraft Alpha")
    existing = json.dumps(
        {
            "uc-A": {"id": "uc-A", "added": [111], "removed": []},
            "uc-B": {"id": "uc-B", "added": [222], "removed": []},
        }
    )
    user = _write_user(tmp_path, _localconfig(existing))

    sync_user_collections(_config(), _instances(tmp_path), [user])

    collections = _read_localconfig_collections(user / "config" / "localconfig.vdf")
    # existing collections keep their order, ours appends at the end
    assert list(collections) == ["uc-A", "uc-B", "from-tag-Minecraft"]
    mc = collections["from-tag-Minecraft"]
    assert mc["id"] == "from-tag-Minecraft"
    assert appid in mc["added"]
    # untouched collections keep their app ids
    assert collections["uc-A"]["added"] == [111]
    assert collections["uc-B"]["added"] == [222]


def test_localconfig_collections_inserted_when_missing(tmp_path: Path) -> None:
    user = _write_user(tmp_path, _localconfig(None))

    sync_user_collections(_config(), _instances(tmp_path), [user])

    collections = _read_localconfig_collections(user / "config" / "localconfig.vdf")
    assert collections["from-tag-Minecraft"]["added"]


def test_localconfig_collections_sync_is_idempotent(tmp_path: Path) -> None:
    user = _write_user(tmp_path, _localconfig(None))
    path = user / "config" / "localconfig.vdf"

    sync_user_collections(_config(), _instances(tmp_path), [user])
    after_first = path.read_text()
    sync_user_collections(_config(), _instances(tmp_path), [user])
    assert path.read_text() == after_first


def test_localconfig_without_webstorage_warns(tmp_path: Path, capsys: Any) -> None:
    user = _write_user(tmp_path, '"UserLocalConfigStore"\n{\n}\n')
    before = (user / "config" / "localconfig.vdf").read_text()

    sync_user_collections(_config(), _instances(tmp_path), [user])

    assert (user / "config" / "localconfig.vdf").read_text() == before
    assert "no WebStorage block" in capsys.readouterr().out


def test_localconfig_without_category_skipped(tmp_path: Path) -> None:
    user = _write_user(tmp_path, _localconfig(None))
    before = (user / "config" / "localconfig.vdf").read_text()

    sync_user_collections(_config(category=""), _instances(tmp_path), [user])

    assert (user / "config" / "localconfig.vdf").read_text() == before


# ── cloud-storage-namespace-1.json ────────────────────────────


def _write_cloudstorage(tmp_path: Path, data: Any) -> Path:
    user = _write_user(tmp_path, _localconfig(None))
    cloud = user / "config" / "cloudstorage"
    cloud.mkdir(parents=True, exist_ok=True)
    (cloud / "cloud-storage-namespace-1.json").write_text(
        json.dumps(data, separators=(",", ":"))
    )
    return user


def _read_cloudstorage(path: Path) -> dict[str, Any]:
    data = json.loads(
        (
            path / "config" / "cloudstorage" / "cloud-storage-namespace-1.json"
        ).read_text()
    )
    return {pair[0]: pair[1] for pair in data}


def test_cloudstorage_collection_appended(tmp_path: Path) -> None:
    existing = [["GameReleased", {"key": "GameReleased", "timestamp": 1}]]
    user = _write_cloudstorage(tmp_path, existing)
    path = user / "config" / "cloudstorage" / "cloud-storage-namespace-1.json"

    sync_user_collections(_config(), _instances(tmp_path), [user])

    raw = path.read_text()
    data = json.loads(raw)
    assert [pair[0] for pair in data] == [
        "GameReleased",
        "user-collections.from-tag-Minecraft",
    ]
    entry = data[-1][1]
    assert entry["key"] == "user-collections.from-tag-Minecraft"
    value = json.loads(entry["value"])
    assert value["name"] == "Minecraft"
    assert generate_appid("/usr/bin/prismlauncher", "Minecraft Alpha") in value["added"]


def test_cloudstorage_existing_collection_updated_in_place(tmp_path: Path) -> None:
    appids = sorted(
        generate_appid("/usr/bin/prismlauncher", f"Minecraft {n}")
        for n in ("Alpha", "Beta")
    )
    key = "user-collections.from-tag-Minecraft"
    data = [
        ["GameReleased", {"key": "GameReleased", "timestamp": 1}],
        [
            key,
            {
                "key": key,
                "timestamp": 5,
                "value": json.dumps(
                    {"id": key.split(".", 1)[1], "name": "Minecraft", "added": [999]}
                ),
            },
        ],
    ]
    user = _write_cloudstorage(tmp_path, data)

    sync_user_collections(_config(), _instances(tmp_path), [user])

    entries = _read_cloudstorage(user)
    assert list(entries) == ["GameReleased", key]
    value = json.loads(entries[key]["value"])
    assert value["added"] == [999, *appids]


def test_cloudstorage_no_change_skips_write(tmp_path: Path) -> None:
    appids = sorted(
        generate_appid("/usr/bin/prismlauncher", f"Minecraft {n}")
        for n in ("Alpha", "Beta")
    )
    key = "user-collections.from-tag-Minecraft"
    value = json.dumps(
        {"id": "from-tag-Minecraft", "name": "Minecraft", "added": appids}
    )
    data = [[key, {"key": key, "timestamp": 5, "value": value}]]
    user = _write_cloudstorage(tmp_path, data)
    path = user / "config" / "cloudstorage" / "cloud-storage-namespace-1.json"

    sync_user_collections(_config(), _instances(tmp_path), [user])

    assert path.read_text() == json.dumps(data, separators=(",", ":"))


def test_cloudstorage_missing_file_warns(tmp_path: Path, capsys: Any) -> None:
    user = _write_user(tmp_path, _localconfig(None))

    sync_user_collections(_config(), _instances(tmp_path), [user])

    assert "no cloud storage file" in capsys.readouterr().out
