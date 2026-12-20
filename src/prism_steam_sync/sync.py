"""Sync all Prism instances into Steam, banners, and the export target."""

from __future__ import annotations

from typing import TYPE_CHECKING

from prism_steam_sync.banners import sync_banners
from prism_steam_sync.collections import sync_user_collections
from prism_steam_sync.config import get_instances_dir, load_config
from prism_steam_sync.export import sync_ini_export
from prism_steam_sync.hicolor import sync_hicolor_icons
from prism_steam_sync.instances import discover_instances
from prism_steam_sync.steam import find_userdata_dirs, log, sync_shortcuts

if TYPE_CHECKING:
    import configparser


def sync(config: configparser.ConfigParser | None = None) -> None:
    """Full reconciliation of Steam shortcuts with current Prism state."""
    if config is None:
        config = load_config()

    log("Starting sync…")

    instances = discover_instances(get_instances_dir(config))
    if not instances:
        log("No Prism instances found")

    sync_shortcuts(config, instances)
    sync_banners(config, instances)
    sync_ini_export(config, instances)
    sync_user_collections(config, instances, find_userdata_dirs(config))
    sync_hicolor_icons(config, instances)

    log(f"Sync complete ({len(instances)} instance(s)).")
