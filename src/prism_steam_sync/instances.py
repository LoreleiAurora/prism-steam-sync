"""Discover Prism Launcher instances on disk."""

from __future__ import annotations

import re
from pathlib import Path


def get_instance_name(instance_dir: Path) -> str | None:
    """Return the display name from instance.cfg, or None."""
    cfg = instance_dir / "instance.cfg"
    if not cfg.is_file():
        return None
    try:
        for line in cfg.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("name="):
                return line[len("name=") :].strip() or None
    except OSError:
        pass
    return None


def get_icon_key(instance_dir: Path) -> str | None:
    """Return the iconKey from instance.cfg, or None."""
    cfg = instance_dir / "instance.cfg"
    if not cfg.is_file():
        return None
    try:
        for line in cfg.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("iconKey="):
                return line[len("iconKey=") :].strip() or None
    except OSError:
        pass
    return None


def find_instance_icon(instance_dir: Path) -> Path | None:
    """Pick the icon an instance should show, the way Prism would.

    Custom iconKey: the central library icon wins. Default key: Prism's own
    app icon. instance.png is only a last resort.
    """
    icon_key = get_icon_key(instance_dir)
    if icon_key and icon_key != "default":
        library_icon = find_library_icon(instance_dir.parent, icon_key)
        if library_icon is not None:
            return library_icon

    icon_png = instance_dir / "icon.png"
    if icon_key == "default":
        app_icon = find_prism_app_icon()
        if app_icon is not None:
            return app_icon
        return icon_png if icon_png.is_file() else None

    if icon_png.is_file():
        return icon_png
    return find_prism_app_icon()


def find_library_icon(data_dir: Path, icon_key: str) -> Path | None:
    """Find an icon in Prism's central icon library by key.

    Prism stores icons as icons/<key>/<WxH>/icon.png (and scalable SVGs, which
    Steam can't use). The largest raster size wins.
    """
    key_dir = data_dir / "icons" / icon_key
    if not key_dir.is_dir():
        return None
    best: tuple[int, Path] | None = None
    for size_dir in key_dir.iterdir():
        match = re.fullmatch(r"(\d+)x\1", size_dir.name)
        if not match or not size_dir.is_dir():
            continue
        icon = size_dir / "icon.png"
        if not icon.is_file():
            continue
        size = int(match.group(1))
        if best is None or size > best[0]:
            best = (size, icon)
    return best[1] if best else None


def find_prism_app_icon() -> Path | None:
    """Find Prism's own app icon in the XDG hicolor theme."""
    bases = [Path.home() / ".local/share/icons", Path("/usr/share/icons")]
    sizes = ["256x256", "128x128", "64x64", "48x48", "32x32"]
    for base in bases:
        for size in sizes:
            icon = base / size / "apps" / "org.prismlauncher.PrismLauncher.png"
            if icon.is_file():
                return icon
    for base in bases:
        hicolor = base / "hicolor"
        if not hicolor.is_dir():
            continue
        for size_dir in hicolor.iterdir():
            icon = size_dir / "apps" / "org.prismlauncher.PrismLauncher.png"
            if icon.is_file():
                return icon
    return None


def discover_instances(instances_dir: Path) -> list[tuple[str, Path]]:
    """Return [(display_name, path), ...] for every valid instance."""
    if not instances_dir.is_dir():
        return []
    out: list[tuple[str, Path]] = []
    for child in sorted(instances_dir.iterdir()):
        if not child.is_dir():
            continue
        name = get_instance_name(child)
        if name:
            out.append((name, child.resolve()))
    return out
