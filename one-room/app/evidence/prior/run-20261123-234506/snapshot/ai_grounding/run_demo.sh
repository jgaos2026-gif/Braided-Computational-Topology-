#!/bin/bash
# One-command full demo: unit tests, then the question-set run.
# Evidence lands in evidence/run-<timestamp>/.
set -e
cd "$(dirname "$0")"
python3 -m unittest discover -s tests
python3 run_test.py
