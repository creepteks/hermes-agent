"""``hermes companions`` subcommand parser."""

from __future__ import annotations

import logging


def build_companions_parser(subparsers) -> None:
    """Attach the ``companions`` subcommand to ``subparsers``."""
    companions_parser = subparsers.add_parser(
        "companions", aliases=["pets"],  # `hermes pets`: the pre-rename name
        help="Browse, install, and select petdex animated companions",
        description="Petdex (https://github.com/crafter-station/petdex) is a public "
            "gallery of animated sprite companions for coding agents. Install one "
            "and Hermes shows it reacting to agent activity across the CLI, "
            "TUI, and desktop app.")
    try:
        from hermes_cli.companions import register_cli as _register_companions_cli

        _register_companions_cli(companions_parser)
    except Exception as _exc:  # health: allow BLE001 -- blind catch carried over unchanged from the pre-rename pet code (upstream debt, only the unit name changed)
        logging.getLogger("hermes_cli.main").debug("companions CLI wiring failed: %s", _exc)
