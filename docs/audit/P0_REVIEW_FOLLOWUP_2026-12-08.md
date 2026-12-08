# P0 review follow-up — data honesty, submodules, LFS, file map, readiness

**Date:** 2026-12-08
**Scope:** the review of PR #1 that accepted the CI and count fixes and blocked merge on four data/behaviour items.
**Branch:** `fix/p0-stage0-ci-and-reports`

## 1. Mirror integrity — no check is named that was not run

`MIRROR_LOCKFILE.json` used to stamp `git fsck --full --strict --no-reflogs` with `integrity_result: ok` on all
375 recorded mirrors. Those mirrors were imported when the importer ran `git fsck --connectivity-only`; the newer
command was never executed on them.

Now every mirror carries what was actually recorded:

```json
"integrity": {
  "recorded_command": null,
  "recorded_result": "ok",
  "recorded_at": null,
  "evidence": "legacy_not_recorded",
  "current_standard": "git fsck --full --strict --no-reflogs",
  "rechecked_under_current_standard": false,
  "status": "not_rechecked"
}
```

`status` is `verified_current_standard` only when the registry records that exact command, an `ok` result **and**
`pinned_commit_present: true`; `failed` when a recorded result is not ok; otherwise `not_rechecked`. Current
published state: **375 mirrors, 0 verified under the current standard, 0 durable, `pinned_commit_present: null`,
`bundle_sha256: null`.** The report shows the breakdown, so no reader can take "375 mirrors recorded" for
"375 mirrors verified". `pinned_commit_present` stays `null` until a real re-check exists.

Tests: `test_legacy_integrity_result_is_not_attributed_to_the_new_command`,
`test_current_standard_needs_the_command_and_the_pinned_commit`, `test_lockfile_never_names_a_check_it_did_not_run`.

**Not done, and why:** re-running `git fsck --full --strict` on the 375 mirrors needs the mirror store
(`collection/_store/`), which is gitignored and absent from any clone — and the host sizes recorded (~39.6 GB) do
not fit the ~18 GB available here. Labelling is correct; re-verification is Stage 2 work.

## 2. The three projects with failed submodules

`github.com/bridgecrewio/checkov`, `github.com/hasherezade/hollows_hunter` and `github.com/rizinorg/cutter` were
`dependencies_analyzed` while one submodule each had failed to mirror. Their registry records now say
`partial_submodules`, with a `state_reconciliation` block that keeps the previous state, the reason, the failing
submodule path/URL/error and the date — the evidence is preserved, not deleted.

`reconcile_inventory.import_state()` is now the single place that decides the published state: a record claiming
`dependencies_analyzed` with an unmirrored submodule becomes `partial_submodules` (and an LFS failure becomes
`partial_lfs`), and `integrity.assertions.no_partial_project_claims_completion` fails the build otherwise. The
state is carried into the baseline, the component catalog (new `import_state` field), the CSV, `import_summary.json`
and `IMPORT_REPORT.md`, which now prints 347 `dependencies_analyzed` + 3 `partial_submodules`.

Tests: `test_failed_submodule_forces_partial_state`, `test_no_published_project_with_failed_submodules_is_analyzed`,
`test_failed_lfs_fetch_forces_partial_state`, `test_lfs_success_and_no_submodules_stay_analyzed`.

## 3. R04-B — submodule URLs are never dropped

`normalize_submodule_url()` resolves `https://`, `http://`, `git@host:path`, `ssh://[user@]host[:port]/path`,
absolute `/path` and relative `./`, `../` (resolved against the superproject URL, as git does). Anything else —
`git://`, `file://`, empty, unparseable — returns `(None, reason)`, and the caller records it as
`mirrored: false` with that reason, so `submodule_gate()` sees it. `submodule_gate(subs, declared=N)` also fails
when fewer submodules were evaluated than the project declares, so an empty list can no longer pass for a project
that has submodules.

Tests: six normalisation cases, four rejection cases, `test_an_unresolved_submodule_blocks_the_gate`,
`test_gate_fails_when_fewer_submodules_were_evaluated_than_declared`.

## 4. R04-C — LFS: fetch, integrity and size are three different facts

`git lfs fetch --all` and `git lfs fsck` are now separate results, and only the second one says anything about the
objects being intact:

| What happened | Recorded | Project state |
|---|---|---|
| fetch ok, `git lfs fsck` ok | `lfs_fetch: ok`, `lfs_fsck: ok`, `lfs_integrity: verified` | may stay `dependencies_analyzed` |
| fetch failed | `lfs_fetch: failed: …`, no integrity claim | `partial_lfs` |
| fetch ok, check failed | `lfs_fetch: ok`, `lfs_fsck: failed: …` | `partial_lfs` (objects present, integrity broken) |
| fetch ok, check cannot run | `lfs_fsck: not_verified: <message>` | `lfs_unverified` (not proven — not corrupt, not complete) |

A non-zero exit is read as "the command is missing" only when the output actually says so
(`unknown command`, `not a git-lfs command`, `no such command`, …); any other non-zero exit is a **failure**. A
git-lfs without `fsck` therefore produces `lfs_unverified`, never a pass.

Size: `lfs_bytes` is measured from `lfs/objects` only and is `null` with a reason when that directory is absent; the
mirror total stays in `store_size_mb`. The old `lfs_bytes = store_size_mb` line is gone.

**Detection covers the whole tree — and the old count was wrong.** `detect_lfs()` lists the pinned commit and reads *every* `.gitattributes` in
it, root first and deeper directories later, so a nested rule overrides a shallower one exactly as git does; comments
and `[attr]` macro lines are ignored, and a later `-filter`/`!filter` cancels an earlier `filter=lfs`. `used` is
`None` when the tree could not be listed — that is "not checked", never "does not use LFS" — and such a project is
`lfs_unverified` rather than passing the gate. Records imported before this change carry
`lfs_detection_scope: root_only_not_full_tree` before this change; every imported GitHub mirror was then re-checked
against its **whole tree at the pinned commit** through the GitHub trees API (373 mirrors, all with a pinned commit):
17 have a `.gitattributes` below the root, and exactly one of them — `github.com/comodosecurity/openedr`
(`edrav2/.gitattributes`) — sets `filter=lfs` while the registry said it does not use LFS. That project is now
recorded as using LFS (`needs_review` kept, since it never claimed completion), so the project count for LFS is **6,
not 5**, and every scanned mirror carries `lfs_detection_scope: full_tree_api_scan` with the attribute files found.

The five previously known LFS sources after reclassification:

**The state note says what happened.** `process()` builds the reason from the actual result instead of a fixed
"lfs fetch failed" string: `LFS fetch failed: <stderr>` for a failed fetch, `LFS integrity check failed: <stderr>`
for a failed check, and `LFS integrity not verified: fetch ok, but the check did not run (<message>)` when the check
is unavailable. The same sentence goes into `review_reasons` and into the history note.

**Bytes are measured before any early return.** `store_size_mb` and `lfs_bytes` are recorded right after the fetch,
so a `partial_lfs` or `lfs_unverified` project still reports what is on disk; `lfs_bytes` is `0` only for a project
that does not use LFS, `null` with a reason when `lfs/objects` is absent, and `null` with a different reason when
LFS use itself was never checked.

The five Git LFS sources after reclassification (from `sources/index/registry.json`):

| Source | Git LFS integrity | State |
|---|---|---|
| `github.com/browser-use/browser-use` | `not_verified` (no fsck recorded) | `lfs_unverified` |
| `github.com/jarryshaw/darc` | `not_verified` (no fsck recorded) | `lfs_unverified` |
| `github.com/mandiant/flare-floss` | `not_verified` (no fsck recorded) | `lfs_unverified` |
| `github.com/microsoft/autogen` | `not_verified` (no fsck recorded) | `needs_review` (unchanged reason) |
| `github.com/muckrock/documentcloud` | `not_verified` (no fsck recorded) | `needs_review` (unchanged reason) |
| `github.com/comodosecurity/openedr` | `not_recorded` (found by the full-tree scan; no fetch/check evidence) | `needs_review` (unchanged reason) |

The three reclassified records keep a `state_reconciliation` block with the previous state, the reason and the
date. Re-checking them needs the mirror store; the data now says "not verified" instead of implying it.

Tests: the six required cases — fetch ok + check ok, fetch failed, fetch ok + check failed, check unavailable,
non-zero exit with a message that does not mean "missing command", and a legacy record with no check evidence —
plus `test_measure_lfs_bytes_never_falls_back_to_the_mirror_size`,
`test_lfs_bytes_are_null_when_unmeasured`, and `tests/unit/test_lfs_pipeline.py`, which drives **process()** itself
against a real local repository and asserts the state, the `review_reasons` sentence, the history note and the size
for the fetch-failed, check-failed and check-unavailable paths. Nested-attribute detection, comment/negation
handling and the unlistable-tree case have their own tests.

## 5. The file-map test tests the generator

`tests/structural/test_file_map.py` now imports `scripts.generate_file_map.tracked()` instead of keeping a copy of
the logic, and a regression test monkeypatches the generator's `SKIP` to prove that a generator that stops
excluding a skipped tree fails the comparison.

## 6. What `/ready` means

`/ready` is documented as **control-plane readiness** (`docs/architecture/READINESS_CONTRACT.md`): database,
Alembic head, Redis, the task consumer group, and the worker heartbeats it can see. With
`UIP_READY_REQUIRE_WORKERS=true` — which docker compose sets — readiness also requires a live worker heartbeat and
the consumer group, so the compose smoke job proves workers are running rather than assuming it. The response
carries `"scope": "control_plane"`, and `workers` is now `{"alive": [...], "status": ..., "required": ...}` instead
of a bare list that could be read as "workers ok".

Tests: `test_ready_declares_control_plane_scope`, `test_ready_can_require_live_workers` (integration); the compose
job asserts `ready and scope == control_plane and workers.alive and consumer_group == ok`.

## Verification in this environment

```
python3 scripts/reconcile_inventory.py --check      OK (snapshot 9db7069ce0a84598, 1067 projects)
python3 -m pytest tests/unit/test_reconcile_inventory.py tests/unit/test_import_pipeline.py tests/structural -q
  77 passed
```

**Not run here:** PostgreSQL/Redis integration tests and docker compose (no services in this sandbox); they run in
CI, and the CI run on this commit is the evidence for them.

## Still open (not claimed complete)

- Durable mirror storage + a real restore test on a clean worker: nothing durable exists; 375 mirrors are recorded
  and 0 are stored anywhere but the importing host.
- Re-verifying those 375 mirrors with `git fsck --full --strict`, the three failed submodules (needs storage and
  space: ~39.6 GB recorded vs ~18 GB available), LFS byte accounting, and per-mirror `bundle_sha256`.
- 472 sources still `discovered`; 234 `needs_review` still need a per-reason decision.
- P0-R06: the rejected / unavailable / archived review with the overlapping-bucket rules.
- First external adapter end to end in a real isolation environment.
- Branch protection and required checks (repository admin).
