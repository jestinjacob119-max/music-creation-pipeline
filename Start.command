#!/bin/sh
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
if [ "${MUSIC_PIPELINE_PYTHON+x}" = x ]; then
    python=$MUSIC_PIPELINE_PYTHON
elif [ -x /opt/homebrew/bin/python3.12 ]; then
    python=/opt/homebrew/bin/python3.12
else
    python=$(command -v python3) || { printf '%s\n' 'No Python interpreter available' >&2; exit 2; }
fi
if [ ! -f "$python" ] || [ ! -x "$python" ]; then
    printf '%s\n' "Invalid Python interpreter: $python" >&2
    exit 2
fi
exec "$python" -B scripts/launch.py "$@"
