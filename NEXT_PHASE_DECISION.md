# NEXT_PHASE_DECISION — after P0 baseline reconciliation (2026-12-08)

## What this change closes

| Audit item | State | Evidence |
|---|---|---|
| P0-06 records/reports contradict each other | **closed** | one snapshot id across all derived files; `--check` fails on drift; `integrity.json` aborts the build on a count mismatch |
| P0-07 11 legacy ids unexplained | **closed (with a caveat)** | `sources/identity/source_identity_resolution.csv` — 11 rows with relationship type, confidence and required action. Three are forks/alternatives and are explicitly **not** claimed as the original project |
| P0-08 478 projects without categories, no project_type/maintenance_status | **partly closed** | `COMPONENT_CATALOG.json` gives every project a category set, `project_type` and `maintenance_status` with a reason. `maintenance_status` is `unknown` for most because no last-commit/release evidence was captured — the GitHub API is unauthenticated here (60 req/h) |
| P0-03 fsck/LFS/size/submodule checks | **closed in code** | `git fsck --full --strict --no-reflogs`, LFS before size, `pinned_tree_file_count`, commit/ref/branch/tag counts, `submodule_gate()` blocks advancing to `dependencies_analyzed` |
| P0-05 license evidence (partial) | **partly closed** | `LICENSE_AUDIT.csv` separates detection / file digest / legal review / execution approval; digests exist only where a tree was analysed locally |
| P1-01 CI workflow in the wrong place | **closed (move)** | `.github/workflows/ci.yml` with 5 jobs, drift checks instead of silent regeneration |

## What this change does NOT close

1. **P0-01 durable artifact store — blocked on infrastructure.** No object store, no credentials, no restore target.
   `MIRROR_LOCKFILE.json` is the schema the durable job will consume. Needs: an S3/MinIO endpoint + credentials, and a
   clean worker for the restore test.
2. **P0-02 full import — partly done, then capacity stopped it.** 437 `discovered` + 208 deferred-by-size remain.
   Measured on this host: 34 mirrors in 4 minutes at 6 workers, 2.59 GB for that sample (~76 MB each). The remaining set
   needs ≈33 GB against 16 GB free — so it cannot finish here whatever the batch size. Each run now writes
   `sources/runs/<run_id>.json` with its arguments and free-space readings.
3. **P0-04 submodules — 2 of 3 fixed.** `pe-sieve` and `rizin` now mirror and verify, and their parents returned to
   `dependencies_analyzed`. `checkov/sast/sast_core` still fails with "Repository not found" (private or removed):
   it needs an authorised credential, or your confirmation that the submodule is optional. Until then `checkov`
   stays `partial_submodules` — which is the gate working, not a gap being hidden.
4. **P1-01 branch protection / required checks — not done.** This needs repository admin rights that the credential
   available to me does not have. Someone with admin must enable it after the first workflow run appears.
5. **Per-record triage is now published** (`EXCLUSIONS.csv`, `NEEDS_REVIEW.csv`): 15 non-repository sources, 19
   archived upstreams, 6 confirmed 404, 11 rejected, and `needs_review` split into 208 capacity / 33 license /
   1 transient clone failure. No current source is left with an unexplained state.
6. **P1-08 first real external adapter — not started.** It requires a hardened runner plus the egress proxy wired
   into the tool worker's network namespace; the sandbox here has no Docker daemon, so isolation cannot be tested.
   Writing an adapter I cannot run would violate the "no ready without evidence" rule you set.
6. **P1-02 CI run — not yet.** The workflow has never executed: it was moved into place in this change. The first
   push is what turns "55 tests pass on the agent's machine" into a checkable claim.

## Recommended order from here

1. Push this branch, let the workflow run, fix whatever it reports, then protect `MAIN` (admin step).
2. Decide the storage budget, then run the import batch for the 472 (`import_tool.py --resume --batch-size …`), with
   `sources/runs/<run_id>.json` per execution.
3. Stand up the artifact store, upload the 375 recorded mirrors, run the restore test, flip `durable: true`.
4. Only then pick the first external tool and build the adapter — the environment must be able to run and test it.

## Honest statement of environment limits

- No Docker daemon: `docker compose` and any sandbox/isolation test cannot run here.
- No PostgreSQL/Redis: `tests/integration` cannot run here.
- 18 GB free disk, 4 cores, 7 GB RAM: not enough for the full mirror set (~39.6 GB recorded).
- The GitHub API is unauthenticated in this environment, so per-repo activity/vulnerability data is deferred.
