import sys
from pathlib import Path

# Scripts are standalone CLI files (no install step for users), so tests put
# them on the path explicitly rather than importing an installed package.
SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
