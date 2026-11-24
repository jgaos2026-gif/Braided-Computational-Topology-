#!/bin/bash
# One-command offline end-to-end test.
# Runs the three Navy demos with no network access (network namespace),
# verifies the local audit records, and tests ship/shore reconnection sync.
# Evidence lands in runs/run-<timestamp>/.
set -e
cd "$(dirname "$0")"
python3 -m unittest discover -s tests
python3 offline_runner.py "$@"
