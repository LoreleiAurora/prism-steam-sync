"""Run inotifywait on the instances directory and sync on changes."""

from __future__ import annotations

import select
import shutil
import subprocess
import sys
import time
from typing import TYPE_CHECKING

from prism_steam_sync.config import get_instances_dir, load_config
from prism_steam_sync.steam import is_steam_running, log
from prism_steam_sync.sync import sync

if TYPE_CHECKING:
    import configparser


def drain(proc: subprocess.Popen[str]) -> None:
    """Drain any buffered inotify events (1-second debounce)."""
    stdout = proc.stdout
    assert stdout is not None
    while True:
        ready, _, _ = select.select([stdout], [], [], 1.0)
        if not ready:
            break
        stdout.readline()


def _deferred_sync(config: configparser.ConfigParser) -> None:
    """Wait for Steam to close, then run the pending sync."""
    log("Steam is running — deferring sync until it closes…")
    while is_steam_running(config):
        time.sleep(5)
    log("Steam closed, syncing…")
    sync(config)


def cmd_watch() -> None:
    """Watch the instances directory and re-sync on changes."""
    config = load_config()
    instances_dir = get_instances_dir(config)

    if not shutil.which("inotifywait"):
        log("Error: inotifywait not found — install 'inotify-tools'")
        sys.exit(1)

    if not instances_dir.is_dir():
        log(f"Error: instances directory not found at {instances_dir}")
        sys.exit(1)

    if is_steam_running(config):
        _deferred_sync(config)
    else:
        sync(config)

    log(f"Watching {instances_dir} (1 watch)")

    proc = subprocess.Popen(
        [
            "inotifywait",
            "-m",
            "-e",
            "create",
            "-e",
            "delete",
            "-e",
            "move",
            "--format",
            "%e|%w%f",
            str(instances_dir),
        ],
        stdout=subprocess.PIPE,
        text=True,
    )

    try:
        stdout = proc.stdout
        assert stdout is not None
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
    finally:
        proc.terminate()
