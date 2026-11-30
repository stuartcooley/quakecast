"""Lets `python -m quakecast ...` work the same as the `quakecast` command."""
import sys

from .cli import main

sys.exit(main())
