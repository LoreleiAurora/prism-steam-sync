"""Config loading and accessors for Prism instances and Steam paths."""

from __future__ import annotations

import configparser
from pathlib import Path

# ── Constants ──────────────────────────────────────────────────

CONFIG_DIR = Path.home() / ".config" / "prism-steam-sync"
CONFIG_FILE = CONFIG_DIR / "config.ini"


def _default_values() -> dict[str, dict[str, str]]:
    home = str(Path.home())
    return {
        "prism": {
            "instances_dir": f"{home}/.local/share/PrismLauncher/instances",
            "launch_executable": "/usr/bin/prismlauncher",
            "launch_arg": "--launch",
            "start_dir": "~",
            "icon_strategy": "instance",
            "icon_fallback": (f"{home}/.local/share/PrismLauncher/icons/minecraft.png"),
            "name_prefix": "Minecraft ",
        },
        "steam": {
            "steam_dir": f"{home}/.steam/steam",
            "category": "Minecraft",
        },
        "banners": {
            "enabled": "false",
            "background": "blur",
            "padding": "0.15",
        },
        "export": {
            "enabled": "false",
            "ini_path": "",
            "icon": "prism-{dir}",
        },
        "icons": {
            "icons_dir": f"{home}/.local/share/icons/hicolor",
        },
    }


def _new_config() -> configparser.ConfigParser:
    config = configparser.ConfigParser(interpolation=None)
    config.optionxform = lambda option: option  # type: ignore[method-assign, assignment]
    return config


# ── Config loading ─────────────────────────────────────────────


def load_config() -> configparser.ConfigParser:
    """Load the INI config file, creating defaults if missing."""
    config = _new_config()

    if not CONFIG_FILE.is_file():
        config = _create_initial_config()
        save_config(config)
    else:
        config.read(CONFIG_FILE)
        _fill_missing_defaults(config)

    return config


def save_config(config: configparser.ConfigParser) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_FILE, "w") as f:
        config.write(f)


def _create_initial_config() -> configparser.ConfigParser:
    config = _new_config()

    for section, values in _default_values().items():
        config.add_section(section)
        for key, val in values.items():
            config.set(section, key, val)

    return config


def _fill_missing_defaults(config: configparser.ConfigParser) -> None:
    for section, values in _default_values().items():
        if not config.has_section(section):
            config.add_section(section)
        for key, val in values.items():
            if not config.has_option(section, key):
                config.set(section, key, val)


# ── Path accessors ─────────────────────────────────────────────


def _get_path(config: configparser.ConfigParser, section: str, key: str) -> Path:
    return Path(config.get(section, key)).expanduser()


def get_instances_dir(config: configparser.ConfigParser) -> Path:
    return _get_path(config, "prism", "instances_dir")


def get_name_prefix(config: configparser.ConfigParser) -> str:
    return config.get("prism", "name_prefix")


def get_display_name(config: configparser.ConfigParser, name: str) -> str:
    """Return the shortcut display name with the configured prefix."""
    prefix = get_name_prefix(config)
    return f"{prefix}{name}" if prefix else name


def get_launch_executable(config: configparser.ConfigParser) -> str:
    return config.get("prism", "launch_executable")


def get_launch_arg(config: configparser.ConfigParser) -> str:
    return config.get("prism", "launch_arg")


def get_start_dir(config: configparser.ConfigParser) -> str:
    return str(_get_path(config, "prism", "start_dir"))


def get_icon_strategy(config: configparser.ConfigParser) -> str:
    return config.get("prism", "icon_strategy")


def get_icon_fallback(config: configparser.ConfigParser) -> Path:
    return _get_path(config, "prism", "icon_fallback")


def get_steam_dir(config: configparser.ConfigParser) -> Path:
    return _get_path(config, "steam", "steam_dir")


def get_steam_userdata(config: configparser.ConfigParser) -> Path:
    return get_steam_dir(config) / "userdata"


def get_category(config: configparser.ConfigParser) -> str:
    return config.get("steam", "category")


# ── Banner accessors ───────────────────────────────────────────


def get_banners_enabled(config: configparser.ConfigParser) -> bool:
    return config.getboolean("banners", "enabled")


def get_banner_background(config: configparser.ConfigParser) -> str:
    return config.get("banners", "background")


def get_banner_padding(config: configparser.ConfigParser) -> float:
    return config.getfloat("banners", "padding")


# ── Export accessors ───────────────────────────────────────────


def get_export_enabled(config: configparser.ConfigParser) -> bool:
    return config.getboolean("export", "enabled")


def get_export_ini_path(config: configparser.ConfigParser) -> Path | None:
    """Return the external INI path, or None when not configured."""
    raw = config.get("export", "ini_path").strip()
    if not raw:
        return None
    return Path(raw).expanduser()


def get_export_icon_fmt(config: configparser.ConfigParser) -> str:
    return config.get("export", "icon")


# ── Hicolor icon accessors ─────────────────────────────────────


def get_icons_dir(config: configparser.ConfigParser) -> Path:
    return _get_path(config, "icons", "icons_dir")
