# Prism Steam Sync

Syncs [Prism Launcher](https://prismlauncher.org/) instances to Steam as non-Steam games in a configurable category. Watches the instances directory with inotifywait and re-syncs on changes. Optionally generates Steam grid artwork from each instance's `icon.png` and mirrors instances into another tool's INI file.

## What it does

- Writes every Prism instance into `shortcuts.vdf` as a non-Steam game launching `prismlauncher --launch "<name>"`
- Tags them with a configurable Steam category
- Defers writes while Steam is running so Steam can't clobber `shortcuts.vdf`
- Watches the instances directory (1 watch) and re-syncs on create, delete, and move
- Generates Steam grid artwork (portrait, wide, hero, logo, icon) from each instance's `icon.png` with Pillow, and removes stale images for deleted instances
- Optionally mirrors instances into an external INI file with `[game: ...]` sections (compatible with steam-organizer overrides)

## Install

### Arch Linux

Packages are served from a pacman repo at [pacman.l5i.me](https://pacman.l5i.me/):

```
[lorelei]
SigLevel = Optional
Server = https://pacman.l5i.me/
```

Add that to `/etc/pacman.conf`, then:

```bash
sudo pacman -Syu
sudo pacman -S lorelei/prism-steam-sync           # release build
sudo pacman -S lorelei/prism-steam-sync-git       # dev build from main
systemctl --user daemon-reload
systemctl --user enable --now prism-steam-sync
```

The package installs both user units under `/usr/lib/systemd/user/`. Use `prism-steam-sync-sync.service` for manual or timer-driven one-shot syncs.

### From source

```bash
make install
cp systemd/prism-steam-sync.service ~/.config/systemd/user/
cp systemd/prism-steam-sync-sync.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now prism-steam-sync
```

Requires `inotify-tools` for the watcher and `prismlauncher` (AUR). Pillow is optional (`pip install '.[banners]'`) and only needed for banner generation.

Config lives in `~/.config/prism-steam-sync/config.ini` and is created on first run.

## Usage

```bash
prism-steam-sync              # start the watcher (default)
prism-steam-sync sync         # run one sync and exit (requires Steam closed)
prism-steam-sync doctor       # check dependencies, paths, and Steam data
```

## Releasing

If a change affects users, add a file under `.changeset/` (see `.changeset/README.md`). On merge to `main`, the release workflow opens a `chore(release): X.Y.Z` PR that bumps the version in `pyproject.toml` and `src/prism_steam_sync/__init__.py` and adds the entries to `CHANGELOG.md`. Merging that PR tags `vX.Y.Z` and publishes a GitHub release with the built wheel and sdist. The [pacman repo](https://pacman.l5i.me/) gets the matching package automatically.
