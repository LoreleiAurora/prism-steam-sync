"""Generate Steam grid artwork from instance icons with Pillow."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from prism_steam_sync.config import (
    get_banner_background,
    get_banner_padding,
    get_banners_enabled,
    get_display_name,
    get_launch_executable,
    get_steam_dir,
)
from prism_steam_sync.steam import find_userdata_dirs, generate_appid, log

if TYPE_CHECKING:
    import configparser
    from pathlib import Path

try:
    from PIL import Image, ImageFilter, ImageOps

    _PIL = True
except ImportError:
    _PIL = False

# ── Constants ──────────────────────────────────────────────────

GRID_SIZES: dict[str, tuple[int, int]] = {
    "": (920, 430),  # wide
    "p": (600, 900),  # portrait
    "_hero": (1920, 620),
    "_logo": (640, 360),
    "_icon": (32, 32),
}

GRID_FILE_RE = re.compile(r"^(\d+)(p|_hero|_logo|_icon)?\.png$")


def grid_filenames(appid: int) -> dict[str, str]:
    """Map each grid slot key to its Steam grid filename."""
    return {slot: f"{appid}{slot}.png" for slot in GRID_SIZES}


def find_grid_dir(config: configparser.ConfigParser) -> Path | None:
    """Return the first user's grid directory, creating it if missing."""
    for user_dir in find_userdata_dirs(config):
        grid = user_dir / "config" / "grid"
        grid.mkdir(parents=True, exist_ok=True)
        return grid
    return None


def remove_stale_banners(grid_dir: Path, managed: set[str]) -> int:
    """Delete managed grid images that are no longer tracked."""
    removed = 0
    for file in sorted(grid_dir.iterdir()):
        match = GRID_FILE_RE.match(file.name)
        if not match or not int(match.group(1)) & 0x80000000:
            continue
        if file.name in managed:
            continue
        file.unlink(missing_ok=True)
        removed += 1
    return removed


def _fit_icon(
    icon: Image.Image,
    target_w: int,
    target_h: int,
    padding: float,
) -> tuple[Image.Image, int, int]:
    avail_w = int(target_w * (1 - 2 * padding))
    avail_h = int(target_h * (1 - 2 * padding))
    icon.thumbnail((avail_w, avail_h), Image.Resampling.LANCZOS)
    x = (target_w - icon.width) // 2
    y = (target_h - icon.height) // 2
    return icon, x, y


def _make_bg(
    icon: Image.Image,
    target_w: int,
    target_h: int,
    bg_mode: str,
) -> Image.Image:
    if bg_mode == "blur":
        bg = ImageOps.fit(icon, (target_w, target_h), Image.Resampling.LANCZOS)
        bg = bg.filter(ImageFilter.GaussianBlur(radius=60))
        overlay = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 60))
        return Image.alpha_composite(bg, overlay)
    colour = bg_mode.lstrip("#")
    rgb = tuple(int(colour[i : i + 2], 16) for i in (0, 2, 4))
    return Image.new("RGBA", (target_w, target_h), (*rgb, 255))


def generate_banner(
    icon_path: Path,
    dest_path: Path,
    slot_key: str,
    bg_mode: str,
    padding: float,
) -> bool:
    """Render one grid image. Returns False when unsupported or failed."""
    target = GRID_SIZES.get(slot_key)
    if target is None or not _PIL:
        return False
    try:
        icon = Image.open(icon_path).convert("RGBA")
    except Exception as e:
        log(f"Warning: failed to open {icon_path}: {e}")
        return False

    width, height = target

    if slot_key == "_logo":
        canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        fitted, x, y = _fit_icon(icon.copy(), width, height, padding)
        canvas.paste(fitted, (x, y), fitted)
        canvas.save(dest_path, "PNG")
        return True

    if slot_key == "_icon":
        icon.resize((width, height), Image.Resampling.LANCZOS).save(dest_path, "PNG")
        return True

    bg = _make_bg(icon, width, height, bg_mode)
    fitted, x, y = _fit_icon(icon.copy(), width, height, padding)
    bg.paste(fitted, (x, y), fitted)
    bg.convert("RGB").save(dest_path, "PNG")
    return True


def sync_banners(
    config: configparser.ConfigParser,
    instances: list[tuple[str, Path]],
) -> None:
    """Generate and clean Steam grid images for all instances."""
    if not get_banners_enabled(config):
        return
    if not _PIL:
        log(
            "Warning: Pillow not installed, skipping banner generation "
            "(pip install '.[banners]')"
        )
        return

    grid_dir = find_grid_dir(config)
    if grid_dir is None:
        log(f"Warning: no Steam userdata directories under {get_steam_dir(config)}")
        return

    bg_mode = get_banner_background(config)
    padding = get_banner_padding(config)
    exe = get_launch_executable(config)
    managed: set[str] = set()
    generated = 0

    for name, instance_dir in instances:
        icon_path = instance_dir / "icon.png"
        if not icon_path.is_file():
            log(f"Warning: no icon.png for '{name}', skipping banners")
            continue
        appid = generate_appid(exe, get_display_name(config, name))
        for slot, filename in grid_filenames(appid).items():
            if generate_banner(icon_path, grid_dir / filename, slot, bg_mode, padding):
                generated += 1
                managed.add(filename)

    removed = remove_stale_banners(grid_dir, managed)
    log(
        f"Banners: generated {generated}, removed {removed} stale, "
        f"for {len(instances)} instance(s)"
    )
