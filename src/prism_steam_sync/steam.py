"""Manage non-Steam shortcuts for Prism instances in shortcuts.vdf."""

from __future__ import annotations

import subprocess
import time
import zlib
from typing import TYPE_CHECKING, Any

from prism_steam_sync.config import (
    get_category,
    get_display_name,
    get_icon_fallback,
    get_icon_strategy,
    get_launch_arg,
    get_launch_executable,
    get_start_dir,
    get_steam_dir,
    get_steam_userdata,
)
from prism_steam_sync.instances import find_instance_icon
from prism_steam_sync.vdf import parse_binary_vdf, write_binary_vdf

if TYPE_CHECKING:
    import configparser
    from pathlib import Path


def log(msg: str) -> None:
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    print(f"{ts} - {msg}", flush=True)


def generate_appid(exe: str, name: str) -> int:
    """Deterministic non-Steam app id, same scheme Steam uses."""
    return (zlib.crc32(f"{exe}{name}".encode()) | 0x80000000) & 0xFFFFFFFF


def find_userdata_dirs(config: configparser.ConfigParser) -> list[Path]:
    """Find userdata/<steamid> directories (one per Steam user)."""
    userdata = get_steam_userdata(config)
    if not userdata.is_dir():
        return []
    return sorted(c for c in userdata.iterdir() if c.is_dir() and c.name.isdigit())


def find_shortcuts_files(config: configparser.ConfigParser) -> list[Path]:
    """Find all shortcuts.vdf files (one per Steam user)."""
    files: list[Path] = []
    for user_dir in find_userdata_dirs(config):
        cfg = user_dir / "config" / "shortcuts.vdf"
        if cfg.is_file():
            files.append(cfg)
    return files


def ensure_shortcuts_files(config: configparser.ConfigParser) -> list[Path]:
    """Like find_shortcuts_files, but creates missing paths."""
    files: list[Path] = []
    for user_dir in find_userdata_dirs(config):
        cfg_dir = user_dir / "config"
        cfg_dir.mkdir(parents=True, exist_ok=True)
        files.append(cfg_dir / "shortcuts.vdf")
    return files


def read_shortcuts(path: Path) -> dict[str, Any]:
    """Read a shortcuts.vdf file into a nested dict."""
    try:
        data = path.read_bytes()
    except OSError:
        return {}
    if not data:
        return {}
    return parse_binary_vdf(data)


def is_steam_running(config: configparser.ConfigParser) -> bool:
    """Check whether Steam is running via pgrep, falling back to pidof."""
    try:
        result = subprocess.run(["pgrep", "-x", "steam"], capture_output=True)
        return result.returncode == 0
    except FileNotFoundError:
        try:
            result = subprocess.run(["pidof", "steam"], capture_output=True)
            return result.returncode == 0
        except FileNotFoundError:
            return False


def resolve_icon(config: configparser.ConfigParser, instance_dir: Path) -> str:
    """Return the icon path to store in a shortcut ("" for none).

    Mirrors what Prism shows: the central library icon for the instance's
    iconKey, or Prism's own app icon for the default key. instance.png only
    counts when there is no library icon behind it.
    """
    if get_icon_strategy(config) == "none":
        return ""
    icon = find_instance_icon(instance_dir)
    if icon is not None:
        return str(icon)
    if get_icon_strategy(config) == "fallback":
        fallback = get_icon_fallback(config)
        if fallback.is_file():
            return str(fallback)
    return ""


def build_shortcut(
    config: configparser.ConfigParser, name: str, instance_dir: Path
) -> dict[str, Any]:
    """Build one non-Steam shortcut entry for shortcuts.vdf."""
    exe = get_launch_executable(config)
    display = get_display_name(config, name)
    entry: dict[str, Any] = {
        "appid": generate_appid(exe, display),
        "AppName": display,
        "Exe": f'"{exe}"',
        "StartDir": get_start_dir(config),
        "icon": resolve_icon(config, instance_dir),
        "ShortcutPath": "",
        "LaunchOptions": f'{get_launch_arg(config)} "{name}"',
        "IsHidden": 0,
        "AllowDesktopConfig": 1,
        "AllowOverlay": 1,
        "openvr": 0,
        "Devkit": 0,
        "DevkitGameID": "",
        "LastPlayTime": 0,
    }
    tags: dict[str, Any] = {}
    category = get_category(config)
    if category:
        tags["0"] = category
    entry["tags"] = tags
    return entry


def _exe_matches(entry: dict[str, Any], exe: str) -> bool:
    entry_exe = entry.get("Exe", entry.get("exe", ""))
    if not isinstance(entry_exe, str):
        return False
    return entry_exe.strip('"') == exe


def sync_shortcuts(
    config: configparser.ConfigParser,
    instances: list[tuple[str, Path]],
) -> None:
    """Replace managed shortcuts with the current instance set."""
    paths = ensure_shortcuts_files(config)
    if not paths:
        log(f"Warning: no Steam userdata directories under {get_steam_dir(config)}")
        return

    exe = get_launch_executable(config)

    for path in paths:
        data = read_shortcuts(path)
        shortcuts = data.get("shortcuts", {})
        if not isinstance(shortcuts, dict):
            shortcuts = {}

        # anything launched by our prismlauncher binary is managed
        # and rebuilt from the current instance set below
        kept: dict[str, Any] = {}
        for key, entry in shortcuts.items():
            if isinstance(entry, dict) and _exe_matches(entry, exe):
                continue
            kept[str(key)] = entry

        for name, instance_dir in instances:
            kept[str(len(kept))] = build_shortcut(config, name, instance_dir)

        data["shortcuts"] = kept
        write_binary_vdf(path, data)

    with_icons = sum(
        1 for _, instance_dir in instances if resolve_icon(config, instance_dir)
    )
    log(
        f"Synced {len(instances)} instance(s) ({with_icons} with icon) "
        f"→ {', '.join(str(p) for p in paths)}"
    )
