"""Allow ``python -m agentviz`` to use the console command implementation."""

from agentviz.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
