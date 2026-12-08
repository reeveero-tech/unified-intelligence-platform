"""
Script: import_report
Status: SUPERSEDED by scripts/reconcile_inventory.py.

The previous version built its counters from the import REGISTRY (1,078 records, including legacy ids that are no
longer in the source lists) while the source index held 1,067 — which is how a 600-row report ended up next to a
1,067-entry index. Reports are now produced only by reconcile_inventory.py, from one snapshot, and that script
refuses to publish when the counters disagree.

This module is kept as a thin, explicit forwarder so old invocations do not silently write stale files.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = [sys.executable, str(ROOT / "scripts" / "reconcile_inventory.py"), *argv]
    print("import_report is superseded; delegating to scripts/reconcile_inventory.py", file=sys.stderr)
    return subprocess.call(cmd)


if __name__ == "__main__":
    raise SystemExit(main())
