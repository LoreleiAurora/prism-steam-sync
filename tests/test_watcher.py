"""Tests for the inotifywait watcher."""

from __future__ import annotations

import os
import textwrap
from typing import Any

import pytest

from prism_steam_sync import config as config_mod
from prism_steam_sync import watcher


def _use_tmp_config(monkeypatch: Any, tmp_path: Any) -> None:
    monkeypatch.setattr(config_mod, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config_mod, "CONFIG_FILE", tmp_path / "config.ini")


def _write_ini(tmp_path: Any) -> None:
    (tmp_path / "config.ini").write_text(
        textwrap.dedent(
            f"""\
            [prism]
            instances_dir = {tmp_path}/instances
            launch_executable = /usr/bin/prismlauncher
            launch_arg = --launch
            start_dir = {tmp_path}
            icon_strategy = instance
            icon_fallback = {tmp_path}/fallback.png
            [steam]
            steam_dir = {tmp_path}/steam
            category = Minecraft
            [banners]
            enabled = false
            background = blur
            padding = 0.15
            [export]
            enabled = false
            ini_path =
            icon = prism-{{dir}}
            """
        )
    )


def test_cmd_watch_exits_without_inotifywait(monkeypatch: Any, tmp_path: Any) -> None:
    _use_tmp_config(monkeypatch, tmp_path)
    _write_ini(tmp_path)
    monkeypatch.setattr(watcher.shutil, "which", lambda name: None)

    with pytest.raises(SystemExit) as exc:
        watcher.cmd_watch()

    assert exc.value.code == 1


def test_cmd_watch_exits_without_instances_dir(monkeypatch: Any, tmp_path: Any) -> None:
    _use_tmp_config(monkeypatch, tmp_path)
    _write_ini(tmp_path)
    monkeypatch.setattr(watcher.shutil, "which", lambda name: "/usr/bin/inotifywait")

    with pytest.raises(SystemExit) as exc:
        watcher.cmd_watch()

    assert exc.value.code == 1


def test_cmd_watch_syncs_and_watches(monkeypatch: Any, tmp_path: Any) -> None:
    _use_tmp_config(monkeypatch, tmp_path)
    _write_ini(tmp_path)
    instances_dir = tmp_path / "instances"
    instances_dir.mkdir()

    monkeypatch.setattr(watcher.shutil, "which", lambda name: "/usr/bin/inotifywait")
    monkeypatch.setattr(watcher, "is_steam_running", lambda cfg: False)
    synced: list[Any] = []
    monkeypatch.setattr(watcher, "sync", lambda cfg: synced.append(cfg))

    popen_args: list[Any] = []

    class FakeProc:
        def __init__(self) -> None:
            self.stdout = open(os.devnull)  # noqa: SIM115
            self.terminated = False

        def terminate(self) -> None:
            self.terminated = True
            self.stdout.close()

    def fake_popen(*args: Any, **kwargs: Any) -> FakeProc:
        popen_args.append(args)
        return FakeProc()

    monkeypatch.setattr(watcher.subprocess, "Popen", fake_popen)

    watcher.cmd_watch()

    assert len(synced) == 1
    assert popen_args[0][0][0] == "inotifywait"
    assert str(instances_dir) in popen_args[0][0]
    # icon changes rewrite icon.png in place, so content events matter too
    assert "modify" in popen_args[0][0]
    assert "close_write" in popen_args[0][0]


def test_watch_paths_covers_each_instance(tmp_path: Any) -> None:
    instances = tmp_path / "instances"
    for name in ("alpha", "beta"):
        (instances / name).mkdir(parents=True)
        (instances / name / "instance.cfg").write_text(f"name={name}\n")
    (instances / "notaninstance").mkdir(parents=True)  # no instance.cfg

    paths = watcher.watch_paths(instances)

    assert paths == [str(instances), str(instances / "alpha"), str(instances / "beta")]


def test_deferred_sync_waits_for_steam(monkeypatch: Any, tmp_path: Any) -> None:
    _use_tmp_config(monkeypatch, tmp_path)

    states = iter([True, True, False])
    sleeps: list[float] = []
    synced: list[Any] = []

    monkeypatch.setattr(watcher, "is_steam_running", lambda cfg: next(states))
    monkeypatch.setattr(watcher.time, "sleep", lambda s: sleeps.append(s))
    monkeypatch.setattr(watcher, "sync", lambda cfg: synced.append(cfg))

    watcher._deferred_sync(None)  # type: ignore[arg-type]

    assert sleeps == [5, 5]
    assert len(synced) == 1
