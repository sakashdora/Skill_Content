"""Single cross-platform entry point."""
import sys

if sys.version_info < (3, 11):
    sys.exit("Content Studio requires Python 3.11 or later.")
from studio.cli import entry

if __name__ == "__main__":
    raise SystemExit(entry())
