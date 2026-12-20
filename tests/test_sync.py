"""Tests for the sync pipeline orchestration."""

from __future__ import annotations

from typing import Any

from prism_steam_sync import sync as sync_mod


def test_sync_calls_all_stages(monkeypatch: Any, tmp_path: Any) -> None:
    calls: list[tuple[str, Any, Any]] = []
    config = object()
    instances: list[tuple[str, Any]] = [("Alpha", tmp_path)]

    monkeypatch.setattr(sync_mod, "get_instances_dir", lambda _: tmp_path)
    monkeypatch.setattr(sync_mod, "discover_instances", lambda _: instances)
    monkeypatch.setattr(
        sync_mod,
        "sync_shortcuts",
        lambda cfg, inst: calls.append(("shortcuts", cfg, inst)),
    )
    monkeypatch.setattr(
        sync_mod,
        "sync_banners",
        lambda cfg, inst: calls.append(("banners", cfg, inst)),
    )
    monkeypatch.setattr(
        sync_mod,
        "sync_ini_export",
        lambda cfg, inst: calls.append(("export", cfg, inst)),
    )
    monkeypatch.setattr(
        sync_mod,
        "sync_user_collections",
        lambda cfg, inst, dirs: calls.append(("collections", cfg, inst)),
    )
    monkeypatch.setattr(
        sync_mod,
        "sync_hicolor_icons",
        lambda cfg, inst: calls.append(("hicolor", cfg, inst)),
    )

    monkeypatch.setattr(sync_mod, "find_userdata_dirs", lambda _: [])
    sync_mod.sync(config)  # type: ignore[arg-type]

    assert [name for name, _, _ in calls] == [
        "shortcuts",
        "banners",
        "export",
        "collections",
        "hicolor",
    ]
    assert all(cfg is config for _, cfg, _ in calls)
    assert all(inst is instances for _, _, inst in calls)


def test_sync_loads_config_when_missing(monkeypatch: Any, tmp_path: Any) -> None:
    load_count: list[int] = []
    received: list[Any] = []

    class FakeConfig:
        pass

    fake_config = FakeConfig()

    def fake_load_config() -> FakeConfig:
        load_count.append(1)
        return fake_config

    monkeypatch.setattr(sync_mod, "load_config", fake_load_config)
    monkeypatch.setattr(sync_mod, "get_instances_dir", lambda _: tmp_path)
    monkeypatch.setattr(sync_mod, "discover_instances", lambda _: [])
    monkeypatch.setattr(
        sync_mod, "sync_shortcuts", lambda cfg, inst: received.append(cfg)
    )
    monkeypatch.setattr(sync_mod, "sync_banners", lambda cfg, inst: None)
    monkeypatch.setattr(sync_mod, "sync_ini_export", lambda cfg, inst: None)
    monkeypatch.setattr(sync_mod, "sync_user_collections", lambda cfg, inst, dirs: None)
    monkeypatch.setattr(sync_mod, "sync_hicolor_icons", lambda cfg, inst: None)
    monkeypatch.setattr(sync_mod, "find_userdata_dirs", lambda _: [])

    sync_mod.sync()

    assert load_count == [1]
    assert received == [fake_config]
