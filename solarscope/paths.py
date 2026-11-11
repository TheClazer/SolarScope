"""Project folder (works from source and from the packaged exe)."""
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    BASE = Path(sys.executable).parent
    if (BASE.parent.parent / "run.py").exists():      # exe built inside the project: use the project's data
        BASE = BASE.parent.parent
else:
    BASE = Path(__file__).resolve().parent.parent
