#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export DJANGO_SETTINGS_MODULE=driveschool.settings
export PYTHONPATH="$PWD/driveschool${PYTHONPATH:+:$PYTHONPATH}"
exec python -m pytest -q verifier "$@"
