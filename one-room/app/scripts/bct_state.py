#!/usr/bin/env python3
"""Helper for the One Room server's /api/bct-state route.

Prints the BCT Computer three-room state as JSON, using the repo's own
build_state(). Reads BCT_COMPUTER_HOME from the environment (the repo copy
installed by Install-BCTComputer-HP.ps1). Prints {"error": ...} on failure
and exits non-zero; the server turns that into available:false.
"""

import json
import os
import sys
from pathlib import Path


def main():
    home = os.environ.get("BCT_COMPUTER_HOME")
    if not home:
        print(json.dumps({"error": "BCT_COMPUTER_HOME is not set"}))
        return 2
    root = Path(home)
    if not (root / "bct_computer" / "rooms_server.py").exists():
        print(json.dumps({"error": "bct_computer/rooms_server.py not found under BCT_COMPUTER_HOME"}))
        return 2
    sys.path.insert(0, str(root))
    from bct_computer.rooms_server import build_state

    state = build_state()
    print(json.dumps(state, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
