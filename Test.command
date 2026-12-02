#!/bin/sh
set -eu
cd "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
exec /opt/anaconda3/bin/python3 -m pytest -q -p no:cacheprovider "$@"
