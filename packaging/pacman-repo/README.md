# pacman-repo

Arch Linux packages for Lorelei Aurora applications. The repo lives on
GitHub Pages (served at [pacman.l5i.me](https://pacman.l5i.me/)); add it
to `/etc/pacman.conf` and install with pacman.

## Setup

```
[lorelei]
SigLevel = Optional
Server = https://pacman.l5i.me/
```

Each publish also refreshes `lorelei.gpg`; users who want strict signing
can import it into their pacman keyring and pin the published
fingerprint.

Then run `sudo pacman -Syu`.

## Packages

List and install:

```
pacman -Sl lorelei
sudo pacman -S lorelei/prism-steam-sync
```

The dev build from `main` lives in the same repo:

```
sudo pacman -S lorelei/prism-steam-sync-git
```

## How it is built

`prism-steam-sync` is built from the matching release tarball
(`prism-steam-sync-v<version>.tar.gz`) in the project's Pacman workflow
on a fresh Arch container, so the package always matches the GitHub
release. `prism-steam-sync-git` is built from `main`. Both land in the
same `lorelei` repo, signed by the current `lorelei.gpg`; key rotation
is handled by the pacman-repo-key-rotation playbook.
