#!/usr/bin/env python3
"""Backwards-compatible launcher; prefer the installed kali-mcp-server command."""

import sys
from pathlib import Path

# Support running from a source checkout without an editable installation.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from kali_mcp.server import main


if __name__ == "__main__":
    main()
