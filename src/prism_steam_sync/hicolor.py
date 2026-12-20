"""Install Prism instance icons into the hicolor icon theme.

The INI export points at icons named like `prism-<dir>`. steam-organizer uses
that name as the Icon= for its `.desktop` files and `.directory` folder icons,
so the named icon has to exist in the hicolor theme or the folder icon won't
show up.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import TYPE_CHECKING

from prism_steam_sync.config import (
    get_export_icon_fmt,
    get_icons_dir,
)
from prism_steam_sync.steam import log, resolve_icon

if TYPE_CHECKING:
    import configparser

try:
    from PIL import Image

    _PIL = True
except ImportError:
    _PIL = False

ICON_SIZE = 256


def icon_name(config: configparser.ConfigParser, instance_dir: Path) -> str:
    """Return the hicolor icon name exported for an instance."""
    fmt = get_export_icon_fmt(config)
    return fmt.replace("{dir}", instance_dir.name.lower())


def _install(source: Path, dest: Path) -> bool:
    """Copy or convert one icon into the hicolor theme."""
    if dest.is_file() and dest.read_bytes() == source.read_bytes():
        return False
    header = source.read_bytes()[:8]
    if header[:8] == b"\x89PNG\r\n\x1a\n":
        shutil.copy2(source, dest)
        return True
    if not _PIL:
        log(
            "Warning: Pillow not installed, cannot convert "
            f"{source} (pip install '.[banners]')"
        )
        return False
    try:
        with Image.open(source) as loaded:
            img = loaded.convert("RGBA")
            img.thumbnail((ICON_SIZE, ICON_SIZE), Image.Resampling.LANCZOS)
            img.save(dest, "PNG")
    except Exception as e:
        log(f"Warning: failed to convert {source}: {e}")
        return False
    return True


def remove_stale_icons(icons_dir: Path, prefix: str, managed: set[str]) -> int:
    """Delete managed hicolor icons that no longer map to an instance."""
    removed = 0
    apps = icons_dir / f"{ICON_SIZE}x{ICON_SIZE}" / "apps"
    if not apps.is_dir():
        return 0
    for file in sorted(apps.iterdir()):
        if not file.name.startswith(prefix) or file.suffix != ".png":
            continue
        if file.name in managed:
            continue
        file.unlink()
        removed += 1
    return removed


def sync_hicolor_icons(
    config: configparser.ConfigParser,
    instances: list[tuple[str, Path]],
) -> None:
    """Install instance icons under their exported names in hicolor."""
    icons_dir = get_icons_dir(config)
    prefix = get_export_icon_fmt(config).split("{dir}")[0]
    managed: set[str] = set()
    installed = 0

    for _, instance_dir in instances:
        name = icon_name(config, instance_dir)
        icon = resolve_icon(config, instance_dir)
        if not icon:
            continue
        apps_dir = icons_dir / f"{ICON_SIZE}x{ICON_SIZE}" / "apps"
        apps_dir.mkdir(parents=True, exist_ok=True)
        if _install(Path(icon), apps_dir / f"{name}.png"):
            installed += 1
        managed.add(f"{name}.png")

    removed = remove_stale_icons(icons_dir, prefix, managed)
    log(
        f"Hicolor icons: installed {installed}, removed {removed} stale, "
        f"for {len(managed)} instance(s)"
    )
