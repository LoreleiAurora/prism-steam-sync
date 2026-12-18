"""Parse the subcommand and call the matching command."""

import sys

from prism_steam_sync.commands import cmd_doctor, cmd_sync
from prism_steam_sync.watcher import cmd_watch

USAGE = """\
Usage: prism-steam-sync <command>

Commands:
  watch   Start the watcher (default)
  sync    Run a single sync and exit (requires Steam closed)
  doctor  Run diagnostics
  help    Show this help
"""


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "watch"

    if cmd in ("watch", ""):
        cmd_watch()
    elif cmd == "sync":
        cmd_sync()
    elif cmd == "doctor":
        cmd_doctor()
    elif cmd in ("help", "-h", "--help"):
        print(USAGE)
    else:
        print(f"Unknown command: {cmd}\n", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        sys.exit(1)
