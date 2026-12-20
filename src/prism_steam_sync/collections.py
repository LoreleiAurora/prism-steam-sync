"""Mirror managed shortcuts into Steam's user collections.

Steam ignores the `tags` block in shortcuts.vdf when it builds categories.
Collections live in `WebStorage > user-collections` inside each user's
localconfig.vdf, and since the September 2025 client also in
`config/cloudstorage/cloud-storage-namespace-1.json`. Collections that come
from shortcut tags use the id `from-tag-<name>`.

Only the collection for the configured category gets created or updated.
Existing collections keep their contents and their order.
"""

from __future__ import annotations

import json
import re
import time
from typing import TYPE_CHECKING, Any

from prism_steam_sync.config import (
    get_category,
    get_display_name,
    get_launch_executable,
)
from prism_steam_sync.steam import generate_appid, log

USER_COLLECTIONS_KEY = "user-collections"
_VALUE_RE = re.compile(r'"user-collections"\s+"((?:[^"\\]|\\.)*)"')
_WEBSTORAGE_RE = re.compile(r'(?m)^([ \t]*)"WebStorage"([ \t]*\n)([ \t]*)\{[ \t]*\n')

if TYPE_CHECKING:
    import configparser
    from pathlib import Path


def _vdf_unescape(value: str) -> str:
    """Undo VDF string escaping, preserving backslashes."""
    return value.replace("\\\\", "\x00").replace('\\"', '"').replace("\x00", "\\")


def _vdf_escape(value: str) -> str:
    """Apply VDF string escaping, preserving backslashes."""
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _collection_id(category: str) -> str:
    return f"from-tag-{category}"


def _managed_appids(
    config: configparser.ConfigParser, instances: list[tuple[str, Path]]
) -> list[int]:
    exe = get_launch_executable(config)
    return sorted(
        {generate_appid(exe, get_display_name(config, name)) for name, _ in instances}
    )


def _merge_added(entry: dict[str, Any], appids: list[int]) -> bool:
    """Add missing app ids to a collection entry, preserving order."""
    added = entry.setdefault("added", [])
    if not isinstance(added, list):
        entry["added"] = added = list(appids)
        return True
    changed = False
    for appid in appids:
        if appid not in added:
            added.append(appid)
            changed = True
    return changed


# ── localconfig.vdf (WebStorage > user-collections) ────────────


def _load_collections(text: str) -> dict[str, Any] | None:
    match = _VALUE_RE.search(text)
    if match is None:
        return None
    raw = _vdf_unescape(match.group(1))
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        log("Warning: user-collections in localconfig.vdf is not valid JSON")
        return None
    if not isinstance(parsed, dict):
        log("Warning: user-collections in localconfig.vdf is not a JSON object")
        return None
    return parsed


def _insert_collections(text: str, vdf_value: str) -> str | None:
    """Insert a user-collections line into the WebStorage block."""
    match = _WEBSTORAGE_RE.search(text)
    if match is None:
        return None
    indent = match.group(3) + "\t"
    line = f'{indent}"user-collections"\t\t"{vdf_value}"\n'
    return text[: match.end()] + line + text[match.end() :]


def _sync_localconfig(path: Path, collection_id: str, appids: list[int]) -> None:
    text = path.read_text(encoding="utf-8", errors="replace")
    collections = _load_collections(text)
    if collections is None:
        if not _WEBSTORAGE_RE.search(text):
            log(f"Warning: no WebStorage block in {path}")
            return
        collections = {}

    entry = collections.get(collection_id)
    if not isinstance(entry, dict):
        entry = {"id": collection_id, "added": [], "removed": []}
        collections[collection_id] = entry
    if not _merge_added(entry, appids) and _VALUE_RE.search(text) is not None:
        return

    vdf_value = _vdf_escape(json.dumps(collections, separators=(",", ":")))
    if _VALUE_RE.search(text) is not None:
        new_text: str | None = _VALUE_RE.sub(
            lambda m: f'"user-collections"\t\t"{vdf_value}"', text, count=1
        )
    else:
        new_text = _insert_collections(text, vdf_value)
    if new_text is None or new_text == text:
        return

    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(new_text, encoding="utf-8")
    tmp.replace(path)
    log(f"Collections: {len(appids)} app id(s) → {collection_id} in {path}")


# ── cloud-storage-namespace-1.json ─────────────────────────────


def _sync_cloudstorage(
    path: Path, collection_id: str, category: str, appids: list[int]
) -> None:
    if not path.is_file():
        log(f"Warning: no cloud storage file at {path}")
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        log(f"Warning: failed to read {path}: {e}")
        return
    if not isinstance(data, list):
        log(f"Warning: unexpected cloud storage format in {path}")
        return

    key = f"{USER_COLLECTIONS_KEY}.{collection_id}"
    index = next(
        (i for i, pair in enumerate(data) if isinstance(pair, list) and pair[0] == key),
        None,
    )
    changed = False
    if index is None:
        pair: list[Any] = [key, {"key": key, "timestamp": int(time.time())}]
        index = len(data)
        data.append(pair)
        changed = True
    entry = data[index][1]
    if not isinstance(entry, dict):
        return

    raw = entry.get("value") or "{}"
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        log(f"Warning: unreadable collection value for {key} in {path}")
        return
    if not isinstance(value, dict):
        value = {}
    value.setdefault("id", collection_id)
    value["name"] = category
    if _merge_added(value, appids):
        entry["value"] = json.dumps(value, separators=(",", ":"))
        entry["timestamp"] = int(time.time())
        changed = True

    if not changed:
        return
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    tmp.replace(path)
    log(f"Collections: {len(appids)} app id(s) → {collection_id} in {path}")


def sync_user_collections(
    config: configparser.ConfigParser,
    instances: list[tuple[str, Path]],
    user_dirs: list[Path],
) -> None:
    """Point the configured category at the managed shortcut app ids."""
    category = get_category(config)
    if not category:
        return
    appids = _managed_appids(config, instances)
    if not appids:
        return
    collection_id = _collection_id(category)

    for user_dir in user_dirs:
        config_dir = user_dir / "config"
        localconfig = config_dir / "localconfig.vdf"
        if localconfig.is_file():
            _sync_localconfig(localconfig, collection_id, appids)
        else:
            log(f"Warning: no localconfig.vdf in {user_dir}")
        _sync_cloudstorage(
            config_dir / "cloudstorage" / "cloud-storage-namespace-1.json",
            collection_id,
            category,
            appids,
        )
