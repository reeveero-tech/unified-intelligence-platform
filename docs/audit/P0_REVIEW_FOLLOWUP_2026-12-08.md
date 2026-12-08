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

## 4. R04-C — a failed LFS fetch blocks completion

`git lfs fetch --all` runs before the completion decision, and `lfs_gate()` returns `partial_lfs` when it fails;
the record keeps the command, the result and the reason, and the project does not reach `dependencies_analyzed`.
`git lfs fsck` is run after a successful fetch; a failure of the check is also blocking, and a git-lfs build
without the `fsck` subcommand is recorded as `lfs_fsck: unavailable` rather than as a pass. A project without LFS
is recorded as such and never blocks.

Tests: `test_lfs_failure_returns_the_partial_state`, `test_no_lfs_is_not_a_blocker`,
`test_fetch_lfs_records_the_command_and_the_failure`.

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
