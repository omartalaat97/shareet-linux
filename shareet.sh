#!/bin/sh
# Run Shareet from this folder.
cd "$(dirname "$0")" && exec python3 -m shareet "$@"
