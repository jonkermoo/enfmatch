def main() -> None:
    """Entry point for the `enfmatch` command (see enfmatch.cli)."""
    import sys

    from enfmatch.cli import main as cli_main

    sys.exit(cli_main())
