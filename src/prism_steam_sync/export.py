"""Mirror Prism instances into an external tool's INI file."""

from __future__ import annotations

import configparser
from pathlib import Path

from prism_steam_sync.config import (
    get_display_name,
    get_export_enabled,
    get_export_icon_fmt,
    get_export_ini_path,
    get_instances_dir,
)
from prism_steam_sync.steam import log

GAME_SECTION_PREFIX = "game: "


def _new_parser() -> configparser.ConfigParser:
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = lambda option: option  # type: ignore[method-assign, assignment]
    return parser


def sync_ini_export(
    config: configparser.ConfigParser,
    instances: list[tuple[str, Path]],
) -> None:
    """Write [game: ...] sections for each instance, preserving others."""
    if not get_export_enabled(config):
        return
    ini_path = get_export_ini_path(config)
    if ini_path is None:
        log("Warning: export enabled but ini_path not set")
        return

    parser = _new_parser()
    if ini_path.is_file():
        parser.read(ini_path)

    instances_dir = get_instances_dir(config).resolve()
    icon_fmt = get_export_icon_fmt(config)

    # remove our old [game: ...] sections
    for section in list(parser.sections()):
        if not section.startswith(GAME_SECTION_PREFIX):
            continue
        install = parser.get(section, "install_path", fallback="", raw=True)
        if not install:
            continue
        install_path = Path(install).expanduser().resolve()
        if install_path.is_relative_to(instances_dir):
            parser.remove_section(section)

    # add current instances
    for name, instance_dir in instances:
        section = f"{GAME_SECTION_PREFIX}{get_display_name(config, name)}"
        if parser.has_section(section):
            parser.remove_section(section)
        parser.add_section(section)
        dirname = instance_dir.name.lower()
        parser.set(section, "install_path", str(instance_dir))
        parser.set(section, "icon", icon_fmt.replace("{dir}", dirname))

    ini_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = ini_path.with_name(ini_path.name + ".tmp")
    with open(tmp, "w") as f:
        parser.write(f)
    tmp.replace(ini_path)
    log(f"Export: wrote {len(instances)} entry(s) → {ini_path}")
