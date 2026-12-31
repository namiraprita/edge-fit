#!/bin/sh
set -eu
umask 077
export PATH="$HOME/.local/share/edgefit/openshell-0.1.12:/opt/homebrew/bin:$PATH"
cd "$HOME/.local/state/openshell/edgefit"
export OPENSHELL_LOCAL_TLS_DIR="$PWD/tls"
exec "$HOME/.local/share/edgefit/openshell-0.1.12/openshell-gateway" \
  --name edgefit --compute-driver vm --bind-address 127.0.0.1 \
  --db-url "sqlite://$PWD/gateway.sqlite?mode=rwc"
