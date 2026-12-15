"""Module entry point for SafeMed AI experiments.

Allows running:
    python -m experiments <command>
"""

import sys
from experiments.cli import main

if __name__ == "__main__":
    sys.exit(main())
