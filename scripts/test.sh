#!/usr/bin/env bash
# One-command test run for the BCT core (tests/ only; one-room/ snapshots are not collected).
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests "$@"
