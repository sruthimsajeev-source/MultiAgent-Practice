import sys
from pathlib import Path

_root = Path(__file__).resolve().parents[2]
_src = _root / "src"
if str(_src) not in sys.path:
    sys.path.insert(0, str(_src))

from testagent.cli import main

if __name__ == "__main__":
    main()
