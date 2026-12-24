"""Backward-compatible command-line entry point."""

from crop_engine.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
