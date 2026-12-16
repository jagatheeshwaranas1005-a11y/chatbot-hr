"""Portable unittest runner, including this PC's local dependency folder."""
import sys
from pathlib import Path
import logging
import unittest

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
if (root / ".deps").exists():
    sys.path.insert(0, str(root / ".deps"))
logging.disable(logging.WARNING)
suite = unittest.defaultTestLoader.discover(str(root / "tests"))
result = unittest.TextTestRunner(verbosity=2).run(suite)
sys.exit(not result.wasSuccessful())
