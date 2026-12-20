# -*- coding: utf-8 -*-
"""Zero-install launcher: python uux.py <command>"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from uiux.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
