"""Path-based entry point for MCP clients that do not set a working directory."""
import sys

from mcp_slim.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["wrap", *sys.argv[1:]]))
