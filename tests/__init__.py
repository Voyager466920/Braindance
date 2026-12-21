"""Allow unittest discovery before installation as well as from an editable checkout."""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RECORDS = REPO / "records"
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "src" / "compat"))
