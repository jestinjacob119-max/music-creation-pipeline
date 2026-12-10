#!/bin/sh
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
: "${MUSIC_REAL_AUDIO:=0}"
: "${MUSIC_REAL_MODEL:=0}"
: "${MUSIC_REAL_SINGING:=0}"
: "${PYTHONDONTWRITEBYTECODE:=1}"
if [ -z "${TMPDIR:-}" ] && command -v getconf >/dev/null 2>&1; then
    TMPDIR=$(getconf DARWIN_USER_TEMP_DIR 2>/dev/null || true)
fi
if [ -z "${TMPDIR:-}" ] && [ -d /Users/jestin/.hermes/profiles/tessa/cache/scratch ]; then
    TMPDIR=/Users/jestin/.hermes/profiles/tessa/cache/scratch
fi
case "${TMPDIR:-}" in
    /var/folders/*) TMPDIR="/private${TMPDIR%/}" ;;
    */) TMPDIR="${TMPDIR%/}" ;;
esac
export MUSIC_REAL_AUDIO MUSIC_REAL_MODEL MUSIC_REAL_SINGING PYTHONDONTWRITEBYTECODE TMPDIR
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
