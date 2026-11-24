#!/bin/bash
# Run the full JGA Governed Linux Hardening demonstration end to end.
# Produces the evidence report in evidence/run-<timestamp>/.
# The demo applies ONLY approved, reversible actions, then rolls them back.
set -e
cd "$(dirname "$0")"
python3 jga_harden.py demo "$@"
