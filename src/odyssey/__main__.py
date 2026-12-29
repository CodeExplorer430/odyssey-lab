"""Allow launching the Odyssey Workbench via `python -m odyssey`."""

from odyssey.cli.lab_cli import main

if __name__ == "__main__":
    raise SystemExit(main())
