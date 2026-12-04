#!/bin/sh
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
if [ "${MUSIC_PIPELINE_PYTHON+x}" = x ]; then
    python=$MUSIC_PIPELINE_PYTHON
elif [ -x /opt/anaconda3/bin/python3 ]; then
    python=/opt/anaconda3/bin/python3
else
    python=$(command -v python3) || { printf '%s\n' 'No Python interpreter available' >&2; exit 2; }
fi
if [ ! -f "$python" ] || [ ! -x "$python" ]; then
    printf '%s\n' "Invalid Python interpreter: $python" >&2
    exit 2
fi
exec "$python" -B -m pytest -q -p no:cacheprovider "$@"
