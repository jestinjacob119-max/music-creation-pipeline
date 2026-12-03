#!/bin/sh
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
export PYTHONDONTWRITEBYTECODE=1
exec /opt/anaconda3/bin/python3 -I -B scripts/check_quality.py "$@"
