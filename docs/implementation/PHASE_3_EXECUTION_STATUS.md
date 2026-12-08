# Phase 3 — Execution Status (honest, evidence-based)

**Date:** 2026-12-08
**Repository:** `reeveero-tech/unified-intelligence-platform`
**Branch reported:** `main` @ `fcd76c9` (green baseline)
**Work-in-progress branch:** `phase3/sandbox-runtime-wip` @ `8e9d9d7` (**NOT merged, has a known defect**)

---

## 1. What was actually verified in this session

| Item | State | Evidence |
|---|---|---|
| PostgreSQL 16 + Redis 7 running in the sandbox | working | `SELECT version()` → 16.16; `redis-cli ping` → PONG |
| Full test suite on real infrastructure | **83 passed, 0 failed** | `pytest tests -q` → `83 passed in 42.11s` |
| Alembic upgrade/downgrade/upgrade repeatable | working | `tests/integration/test_migrations.py` |
| Structural tests scoped correctly | fixed + verified | see §2 |

Baseline before this session: 4 failed, 30 errors (no database reachable, and the structural tests were
scanning `.git/` and `site-packages/` instead of the tracked tree). That is now fixed and green.

---

## 2. Commits on `main` (verified, safe)

### `fcd76c9` — Phase 3: green baseline on real infrastructure
Three real defects fixed:

1. **`tests/structural/test_file_map.py` and `test_headers.py` scanned the working directory.**
   `ROOT.rglob("*")` pulled in `.git/objects/...`, `.venv/lib/python3.12/site-packages/...` and hidden
   directories, so the repository's own structural rules were failing on files the repository does not own.
   Scope is now `git ls-files`. A virtualenv or a downloaded source mirror can no longer influence a repo rule.
2. **`scripts/generate_file_map.py` had the same defect** and had written `.git` internals into
   `ARCHITECTURE_INDEX.json` (53 of 370 entries were `.git/` blobs). Regenerated from the tracked tree.
3. **600 per-source registry records** (`sources/registry/projects/*.json`) demanded 600 stub `.md` sidecars.
   They are generated data records documented collectively in `sources/registry/projects/README.md`; the sidecar
   rule now exempts that path instead of generating noise.
4. `.gitignore` extended (`.venv/`, `*.egg-info/`, `dump.rdb`). `.venv` was accidentally staged once during this
   session and unstaged before any commit; no virtualenv content is in the history.

---

## 3. What was NOT delivered — stated plainly

I did **not** complete the master directive. The directive asks for a production-ready platform; that is not what
this session produced. Specifically:

| Directive requirement | State |
|---|---|
| Sandboxed execution for untrusted third-party tools | **implemented but broken** — isolated branch, does not pass its own tests |
| 93 `SPECIFICATION ONLY` module stubs filled in | **not done** (still 93 stubs) |
| Source registry reconciled to one source of truth | **not done** (1,078 registry ids vs 600 record files; 478 have no record) |
| Real tool executed end-to-end through an adapter | **not done** |
| Workflow persistence in PostgreSQL + API/UI | **not done** (engine exists, storage is file-based) |
| Resource manager / scheduler quotas / backpressure | **not done** |
| Backup + restore proven into a clean environment | **not done** |
| Anti-hallucination evidence contracts | **not done** |
| SBOM / vulnerability scanning / supply chain | **not done** |
| E2E, load, soak, failure-injection tests | **not done** |

---

## 4. The sandbox experiment — what was proven and what failed

This is the most important honest finding, because isolation is the platform's security foundation.

### Proven manually (outside pytest, via direct scripts)
A namespace sandbox was built and each boundary was attacked with a probe program. Observed results:

- **Empty tmpfs root**: the host tree is not cloned. `/home` does not exist inside the sandbox; the repository's
  `.git` is unreachable. (An earlier design that *cloned* `/` and then masked directories **leaked** — the probe
  read `/home/user/webapp/.git/COMMIT_EDITMSG`. That design was discarded.)
- **Read-only root**: `touch /etc/pwned` → `Read-only file system`.
- **Network namespace with no route**: `socket.create_connection(("1.1.1.1", 53))` → blocked; no DNS.
- **Empty `/proc`**: `ls /proc` shows zero PIDs; host process table not enumerable.
- **Cleared capabilities + `no_new_privs`**: `setpriv --inh-caps=-all --bounding-set=-all --no-new-privs` accepted.
- **Single writable path**: only the task work directory is rw; content lands on the host for collection.

### Failed
When driven from `pytest`, the launcher exits with code `2` and **empty stderr**, so 5 of 7 boundary tests fail:

```
assert 2 == 0
ProcessOutcome(exit_code=2, stdout='', stderr='', sandboxed=True, sandbox_backend='namespaces')
```

The failure is real and reproducible. Suspected cause: the `exec` chain
(`chroot → setpriv → env → sh -c '...'`) when the work directory is a `pytest` `tmp_path`. It was not
root-caused before the session budget ran out.

**Decision taken:** the branch is committed as `phase3/sandbox-runtime-wip` with the defect documented in the
commit message, and is **not merged**. `main` keeps `security.tool_isolation`, which refuses to run any
`trust != builtin` tool. That refusal is the existing, tested, honest behaviour: no imported tool is runnable.

### Environment constraints found (relevant to any future attempt)
- `bubblewrap` cannot mount `/proc` here (`Operation not permitted`).
- `newuidmap`/`newgidmap` are installed but blocked (`write to uid_map failed: Operation not permitted`), so the
  sandbox cannot map a uid range — the workload runs as uid 0 *inside* the user namespace with an empty capability
  set. There is no separate unprivileged in-namespace uid on this host.
- Docker is unavailable in the sandbox, so the container isolation path could not be exercised at all.
- Binding `/usr` outside a fresh tmpfs fails on this overlay filesystem (`wrong fs type`); it only works when the
  target is itself a tmpfs. `mount --rbind /` works, which is why the discard-then-mask design was tried first.

---

## 5. Registry inconsistency measured (not fixed)

```
registry.json entries:            1078
per-project record files:          600
registry ids with no record:       478
import_state distribution:  discovered 472 | dependencies_analyzed 350 | needs_review 234 | rejected 22
```

The directive's baseline (1,067 sources) no longer matches the file. The registry, the record files, and the
reports are three partially-disjoint views — exactly the "multiple sources of truth" problem the directive
requires fixing. This was measured, not resolved.

---

## 6. Recommended next step (highest value first)

1. **Root-cause the sandbox launcher exit-2.** Reproduce with the work directory outside `pytest`'s `tmp_path`,
   capture stderr from inside the chroot by writing to a file in `/work` (fd 2 may be closed by an earlier failed
   `exec`). Merge only after all 7 boundary tests pass. Until then, no tool is runnable and that must stay stated
   as such in the README.
2. **Single source of truth for sources.** Make `sources/index/registry.json` the only authority; generate the 600
   record files and every report from it; add a test asserting `len(registry) == len(records)` and that the state
   counts sum to the total.
3. Then, and only then, adapters → real end-to-end tool execution → workflow persistence → backup/restore.

---

## 7. Honest bottom line

`main` is in a **better and provably green** state than when the session started (83 tests pass against real
PostgreSQL and Redis, structural checks now mean something). The platform is **not** closer to the directive's
"production ready" bar: no external tool can execute, and the isolation layer that would allow it is written but
broken and quarantined on a branch.

No claim in this document is based on a test that did not run.
