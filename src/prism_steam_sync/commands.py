"""Implement the commands behind the CLI."""

from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

from prism_steam_sync.config import (
    CONFIG_FILE,
    get_banners_enabled,
    get_category,
    get_export_enabled,
    get_export_ini_path,
    get_instances_dir,
    get_launch_executable,
    get_steam_dir,
    load_config,
)
from prism_steam_sync.instances import discover_instances
from prism_steam_sync.steam import (
    find_shortcuts_files,
    find_userdata_dirs,
    is_steam_running,
    log,
    read_shortcuts,
)
from prism_steam_sync.sync import sync


def cmd_sync() -> None:
    """Run a single sync; refuses while Steam can clobber shortcuts.vdf."""
    config = load_config()
    if is_steam_running(config):
        log(
            "Error: Steam is running. Close it first so it can't "
            "overwrite shortcuts.vdf."
        )
        sys.exit(1)
    sync(config)


def cmd_doctor() -> None:
    """Check dependencies, paths, instances, and Steam data."""
    print("Running diagnostics…\n")
    errors: list[str] = []
    warnings: list[str] = []
    info: list[str] = []

    config = load_config()
    instances_dir = get_instances_dir(config)
    steam_dir = get_steam_dir(config)
    launch_executable = get_launch_executable(config)

    def header(title: str) -> None:
        print("━" * 50)
        print(title)
        print("━" * 50)

    # dependencies
    header("Dependencies")
    if not shutil.which("inotifywait"):
        errors.append("inotifywait not found — install 'inotify-tools'")
        print("  ✗ inotifywait (REQUIRED)")
    else:
        print("  ✓ inotifywait")

    if importlib.util.find_spec("PIL") is not None:
        print("  ✓ Pillow (banner generation)")
    else:
        warnings.append(
            "Pillow not installed — banner generation unavailable "
            "(pip install '.[banners]')"
        )
        print("  ! Pillow not installed (optional)")

    # config
    header("Config")
    if CONFIG_FILE.is_file():
        print(f"  ✓ config file: {CONFIG_FILE}")
    else:
        warnings.append("Config file missing — will be created on next run")
        print(f"  ! config file missing: {CONFIG_FILE}")
    print(f"  · category: '{get_category(config)}'")

    # paths and instances
    header("Paths and instances")
    if instances_dir.is_dir():
        print(f"  ✓ instances directory: {instances_dir}")
        instances = discover_instances(instances_dir)
        if not instances:
            warnings.append("No Prism instances discovered")
            print("  ! no instances discovered")
        else:
            print(f"  ✓ {len(instances)} instance(s)")
            for name, path in instances:
                flags = ""
                if not (path / "icon.png").is_file():
                    flags += " [no icon.png]"
                if not (path / "instance.cfg").is_file():
                    flags += " [no instance.cfg]"
                print(f"  · {name} — {path}{flags}")
    else:
        errors.append(f"Instances directory not found: {instances_dir}")
        print(f"  ✗ instances directory missing: {instances_dir}")

    if Path(launch_executable).is_file():
        print(f"  ✓ prismlauncher: {launch_executable}")
    elif shutil.which("prismlauncher"):
        found = shutil.which("prismlauncher")
        warnings.append(
            f"launch_executable {launch_executable} not found, but "
            f"'prismlauncher' is at {found}"
        )
        print(f"  ! launch_executable missing, found at: {found}")
    else:
        errors.append(f"prismlauncher not found: {launch_executable}")
        print(f"  ✗ prismlauncher missing: {launch_executable}")

    # steam
    header("Steam")
    if steam_dir.is_dir():
        print(f"  ✓ Steam directory: {steam_dir}")
        user_dirs = find_userdata_dirs(config)
        if not user_dirs:
            errors.append(
                "No userdata/<steamid> directory — has Steam been run at least once?"
            )
            print("  ✗ no Steam userdata directories")
        else:
            print(f"  ✓ {len(user_dirs)} userdata directory(ies)")
            shortcuts_files = find_shortcuts_files(config)
            if shortcuts_files:
                print(f"  ✓ {len(shortcuts_files)} shortcuts.vdf file(s)")
                for path in shortcuts_files:
                    try:
                        read_shortcuts(path)
                        print(f"  ✓ shortcuts.vdf parses OK: {path}")
                    except Exception as e:
                        errors.append(f"shortcuts.vdf parse error: {e}")
                        print(f"  ✗ shortcuts.vdf parse error: {path}")
            else:
                warnings.append("No shortcuts.vdf found — will be created on sync")
                print("  ! no shortcuts.vdf found")
    else:
        errors.append(f"Steam directory not found: {steam_dir}")
        print(f"  ✗ Steam directory missing: {steam_dir}")

    if is_steam_running(config):
        warnings.append(
            "Steam is running — shortcuts.vdf writes are deferred until Steam closes"
        )
        print("  ! Steam is running")
    else:
        print("  ✓ Steam not running (safe to sync)")

    # banners
    header("Banners")
    if get_banners_enabled(config):
        print("  ✓ banners enabled")
    else:
        info.append("Banners disabled")
        print("  · banners disabled")

    # export
    header("Export")
    if get_export_enabled(config):
        ini_path = get_export_ini_path(config)
        if ini_path is None:
            errors.append("Export enabled but ini_path not set")
            print("  ✗ export enabled but ini_path not set")
        elif ini_path.parent.is_dir():
            print(f"  ✓ export ini_path: {ini_path}")
        else:
            errors.append(f"Export ini_path parent missing: {ini_path.parent}")
            print(f"  ✗ export ini_path parent missing: {ini_path.parent}")
    else:
        info.append("Export disabled")
        print("  · export disabled")

    # final summary
    print()
    if info:
        print(f"· {len(info)} info")
        for item in info:
            print(f"  • {item}")
    if warnings:
        print(f"\n! {len(warnings)} warning(s)")
        for item in warnings:
            print(f"  • {item}")
    if errors:
        print(f"\n✗ {len(errors)} error(s)")
        for item in errors:
            print(f"  • {item}")
    if not errors and not warnings:
        print("✓ All checks passed")

    sys.exit(1 if errors else 0)
