"""
Tool: uip.demo.echo - internal diagnostic tool for end-to-end tests of the execution path.
Status: IMPLEMENTED. No network access, no external dependencies.
Inputs (argv): --message TEXT, --mode ok|fail|sleep, --seconds N, --entity-type TYPE
Outputs: JSON on stdout {"echo", "length", "entities"?}; mode=fail exits 3 with a message on stderr;
mode=sleep sleeps N seconds then succeeds (used for timeout, cancel and worker-crash tests).
Manifest: manifests/tools/uip.demo.echo.json   Tests: tests/integration/test_e2e.py
"""
import argparse
import json
import sys
import time


def main() -> int:
    p = argparse.ArgumentParser(prog="uip.demo.echo")
    p.add_argument("--message", required=True)
    p.add_argument("--mode", choices=["ok", "fail", "sleep"], default="ok")
    p.add_argument("--seconds", type=float, default=0.0)
    p.add_argument("--entity-type")
    a = p.parse_args()
    if a.mode == "sleep":
        time.sleep(a.seconds)
    if a.mode == "fail":
        print("uip.demo.echo: simulated failure requested", file=sys.stderr)
        return 3
    out = {"echo": a.message, "length": len(a.message)}
    if a.entity_type:
        out["entities"] = [{"type": a.entity_type, "value": a.message}]
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
