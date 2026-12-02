#!/bin/sh
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
exec /opt/homebrew/bin/python3.12 scripts/launch.py "$@"
