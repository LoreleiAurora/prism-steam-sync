# Changelog

## 0.1.1

- Remove stale exported game entries even when the instances directory is reached through a symlink
- Use the icon Prism actually shows for each instance, and install it into the hicolor theme so steam-organizer folder icons resolve
- Name shortcuts with a configurable prefix, `Minecraft ` by default
- Put synced instances into the configured Steam category, in both localconfig.vdf and Steam's cloud storage, without touching existing collections
- Write non-Steam app ids as 32-bit values Steam accepts, and read back app ids Steam itself stores as 64-bit
- Watch each instance directory so icon and config edits trigger a sync, without watching Minecraft's own file churn

## 0.1.0

- Initial release: syncs Prism Launcher instances into Steam as non-Steam games, with Steam grid banners and an external INI export.

## 0.1.0

- Sync Prism Launcher instances into Steam as non-Steam games in a configurable category, launching `prismlauncher --launch "<name>"`.
- Watch the instances directory with inotifywait and re-sync on changes, deferring writes while Steam is running so `shortcuts.vdf` survives.
- Generate Steam grid artwork (portrait, wide, hero, logo, icon) from each instance's `icon.png` with Pillow.
- Mirror instances into an external INI file with `[game: ...]` sections, compatible with steam-organizer overrides.
- Install from the pacman repo at pacman.l5i.me: release packages build automatically from tags, alongside `-git` builds from main.
- Releases run from changesets: the workflow opens a release PR, and merging it tags the version, publishes the GitHub release, and refreshes the pacman package.
