#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")/.."
echo "EdgeFit — sync 29 days of sleep, resting pulse and HRV. Input stays hidden."
exec .venv/bin/python -m edgefit.interfaces.cli sync-recovery
