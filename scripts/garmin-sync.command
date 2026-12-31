#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")/.."
echo "EdgeFit — sync the latest 30 Garmin activities. Input stays hidden."
exec .venv/bin/python -m edgefit.interfaces.cli sync-garmin
