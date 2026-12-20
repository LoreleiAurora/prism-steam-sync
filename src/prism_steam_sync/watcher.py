"""Run inotifywait on the instances directory and sync on changes.

The watch set stays small: the instances directory itself plus one
non-recursive watch per instance directory (1 + N watches). Minecraft never
shows up here. World generation churns files inside `.minecraft/saves/...`,
and inotify does not report changes from nested directories up to their
parents, so playing the game never wakes the watcher. The watch set is only
rebuilt when the list of instances changes.
"""

from __future__ import annotations

import select
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING

from prism_steam_sync.config import get_instances_dir, load_config
from prism_steam_sync.instances import discover_instances
from prism_steam_sync.steam import is_steam_running, log
from prism_steam_sync.sync import sync

if TYPE_CHECKING:
    import configparser

INOTIFY_EVENTS = ["create", "delete", "move", "modify", "close_write"]


def drain(proc: subprocess.Popen[str]) -> None:
    """Drain any buffered inotify events (1-second debounce)."""
    stdout = proc.stdout
    assert stdout is not None
    while True:
        ready, _, _ = select.select([stdout], [], [], 1.0)
        if not ready:
            break
        stdout.readline()


def watch_paths(instances_dir: Path | str) -> list[str]:
    """Return the watch set: instances dir plus one watch per instance."""
    root = Path(instances_dir)
    paths = [str(root)]
    for _, instance_dir in discover_instances(root):
        if str(instance_dir) not in paths:
            paths.append(str(instance_dir))
    return paths


def _start_watcher(paths: list[str]) -> subprocess.Popen[str]:
    proc = subprocess.Popen(
        [
            "inotifywait",
            "-m",
            *(arg for event in INOTIFY_EVENTS for arg in ("-e", event)),
            "--format",
            "%e|%w%f",
            *paths,
        ],
        stdout=subprocess.PIPE,
        text=True,
    )
    log(f"Watching {len(paths)} path(s): {', '.join(paths)}")
    return proc


def _deferred_sync(config: configparser.ConfigParser) -> None:
    """Wait for Steam to close, then run the pending sync."""
    log("Steam is running, deferring sync until it closes...")
    while is_steam_running(config):
        time.sleep(5)
    log("Steam closed, syncing…")
    sync(config)


def cmd_watch() -> None:
    """Watch the instances directory and re-sync on changes."""
    config = load_config()
    instances_dir = get_instances_dir(config)

    if not shutil.which("inotifywait"):
        log("Error: inotifywait not found, install 'inotify-tools'")
        sys.exit(1)

    if not instances_dir.is_dir():
        log(f"Error: instances directory not found at {instances_dir}")
        sys.exit(1)

    if is_steam_running(config):
        _deferred_sync(config)
    else:
        sync(config)

    paths = watch_paths(str(instances_dir))
    proc = _start_watcher(paths)

    try:
        while True:
            stdout = proc.stdout
            assert stdout is not None
            restart = False
            for line in stdout:
                line = line.strip()
                if not line:
                    continue

                drain(proc)
                if is_steam_running(config):
                    _deferred_sync(config)
                else:
                    log("Change detected, syncing…")
                    sync(config)

                new_paths = watch_paths(str(instances_dir))
                if new_paths != paths:
                    log("Instance set changed, rebuilding watches")
                    paths = new_paths
                    restart = True
                    break

            if not restart:
                break
            proc.terminate()
            proc.wait(timeout=10)
            proc = _start_watcher(paths)
    finally:
        proc.terminate()
