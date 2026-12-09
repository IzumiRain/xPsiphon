#!/usr/bin/env bash
# Run the xPsiphon unit tests (standard library only).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
exec python3 -m unittest discover -s tests -p 'test_*.py' -v