from __future__ import annotations

import sys
from pathlib import Path

# Ensure repo root is on sys.path so tests can import `apps.*` modules.
ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

