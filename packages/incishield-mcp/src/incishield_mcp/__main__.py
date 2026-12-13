"""CLI entry point for `python -m incishield_mcp`."""

import sys

from .server import main

if __name__ == "__main__":
    raise SystemExit(main())
