"""FinAgent — Chinese Financial Market Super AI Agent.

Entry point for the CLI application.

Usage:
    finagent --help
    finagent db init
    finagent schedule run-daily
"""

from src.cli.app import main

if __name__ == "__main__":
    main()
