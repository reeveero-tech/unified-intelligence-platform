"""
Component: NetworkAccessPolicies (security/network_access_policies)
Status: IMPLEMENTED (phase 1).
Derives a NetworkPolicy from the manifest + platform mode and decides at execution time:
  - offline mode + tool requires internet  -> blocked (NetworkBlocked) and logged in network_requests
  - tool does not require internet          -> allow_egress=False; runtime runs it in an empty network namespace
  - tool requires internet (online/local_first) -> allow_egress=True, destinations = declared list (enforcement of
    the allowlist itself needs the egress proxy, phase 6; the decision and destinations are logged now)
Tests: tests/integration/test_runtime.py
"""
from __future__ import annotations

from app.contracts.adapter import NetworkPolicy
from app.contracts.manifest import ToolManifest


class NetworkBlocked(RuntimeError):
    code = "network_blocked"


def decide(manifest: ToolManifest, mode: str) -> NetworkPolicy:
    net = manifest.data["network"]
    needs = bool(net.get("requires_internet"))
    if needs and mode == "offline":
        raise NetworkBlocked(f"{manifest.id} requires internet but platform is in offline mode")
    return NetworkPolicy(allow_egress=needs, declared_destinations=list(net.get("declared_destinations", [])))
