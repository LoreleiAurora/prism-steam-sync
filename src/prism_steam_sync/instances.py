"""Discover Prism Launcher instances on disk."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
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
