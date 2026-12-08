# Stage 0 remediation — review `audit/p0-baseline-reconciliation`

**Date:** 2026-12-08
**Review addressed:** `UIP_P0_REVIEW_FINDINGS_AND_REMEDIATION_2026-12-08.md` (disposition: REQUEST CHANGES)
**Branch base:** `514f573` (reviewed head) → this branch
**CI evidence:** run `47968367695` on `dc20294` — **all five jobs green, integration job executed** (see below).

## What was wrong, in one line each

| Finding | Verified defect | Fix |
|---|---|---|
| R01-A | `ARCHITECTURE_INDEX.json` listed **1,149 `.git/` entries** (1,485 entries total): both the generator and the structural test walked the working tree without excluding `.git`, so CI could never match a developer-local index. | `.git` added to `SKIP` in `scripts/generate_file_map.py` and `tests/structural/test_file_map.py`; index and `FILE_MAP.md` regenerated (338 entries); new test asserts no `.git` entry can ever appear. |
| R01-B | Compose smoke probed `http://127.0.0.1:8080/api/ready`; the route is `/ready` (nginx `location = /ready` → api `/ready`), so the probe could only 404. | Probe moved to `/ready` and it now requires the JSON body to carry `ready: true`; a bare HTTP 200 is not readiness. `/health` stays the liveness check. |
| R02-A | `snapshot_id` hashed only index + validation + registry; descriptions and taxonomy change output, and the identity CSV was read and discarded. | Fingerprint is now the digest of **six** input digests (index, validation, registry, descriptions, taxonomy, identity), each also recorded in `snapshot`; the identity CSV now produces output (see R03). |
| R02-B | `--check` verified 7 files and `per_project_files` was `len(inventory)` computed in memory — it proved nothing about 1,067 files on disk. | `--check` now verifies the exact filename ↔ source-id mapping on disk, compares the **content** of every per-project record, and flags missing, stale and changed records. `per_project_files_expected` + `legacy_project_files` replace the fake count. |
| R02-C | `projects.csv` still had 600 rows beside the 1,067-row `IMPORT_PROJECTS.csv`. | `projects.csv` is republished as a byte-identical compatibility copy (1,067 rows) and is compared on every `--check`, so a stale row count fails the build. |
| R02-D | `IMPORT_REPORT.md` said 1,032 reachable Git repositories (correct: 1,046 = 1,027 active + 19 archived) and was hand-written. | The report is now rendered by `scripts/reconcile_inventory.py` from the snapshot; the partition is asserted to sum to 1,067 before anything is written. |
| R02-E | `write()` wrote files sequentially; a crash could leave half a report set. | `publish()` stages every output, validates the staged set, then `os.replace`s each file. A crash leaves `.publish-in-progress`, and both `--check` and the next run fail closed until `--republish`. |
| R03 | `source_identity_resolution.csv` was parsed and dropped; every `legacy_alias` was `None`. | New generated `SOURCE_IDENTITY_RESOLUTION.json`: one record per legacy id (11), with canonical id, relationship, confidence, evidence, action, and `status` (`confirmed` 4 / `pending_review` 7); `counts_as_current_project: false`; asserted exactly once each. |
| R04-D | `len(rev-list --all --count .split())` is always 1. | `parse_count()` parses the integer and fails closed on anything else; the importer marks such a mirror `needs_review` instead of recording `1`; tested against real repositories of 1 and 3 commits. |
| R05 (part) | `license_file_sha256` was `""`, indistinguishable from "no license". | Explicit `not_captured`. |

## Local verification (this branch, this machine)

```
python3 scripts/reconcile_inventory.py --check
  OK: derived reports match a fresh build            (snapshot 8fc39427648b77ba, 1067 projects)
python3 -m pytest tests/unit/test_reconcile_inventory.py tests/unit/test_import_pipeline.py tests/structural -q
  51 passed  (after adding drift tests: 27 unit + 7 structural, all green)
python3 -c "yaml.safe_load(open('.github/workflows/ci.yml'))"
  jobs: backend, import-pipeline, manifests, frontend, compose-smoke
```

Reproduced first, before fixing: `tests/structural/test_file_map.py` failed exactly as in run `47964524459`, and
the committed index carried 1,149 `.git/` paths. Drift detection was exercised by deleting a per-project file,
adding a stale one, editing a record, truncating `projects.csv` and planting an interruption marker — each one
makes `--check` exit 1.

**Not run on the developer machine:** Docker Compose smoke and the backend/integration suites (no Docker daemon,
no backend dependencies here). They ran on CI instead, below.

## CI evidence — run 47968367695 at `dc20294`

| Job | Result | Evidence |
|---|---|---|
| frontend build + tests | success | 3 tests passed |
| import pipeline + derived report consistency | success | 19 passed; `reconcile_inventory.py --check` in the run |
| manifest schema validation | success | 2 passed |
| backend unit/structural/integration | success | **67 passed**, then **45 integration passed in 37s** (the integration step really ran; it was skipped in `47964524459`) |
| docker compose smoke | success | `/ready` returned `ready: true` through nginx |

Two CI-only failures were found and fixed on the way, which is why the run is the evidence and not the local pass:

1. `pip install -e backend` leaves `backend/*.egg-info` in the working tree, so the file-map test failed on CI
   while passing locally. The map and its test now read **git's index** (`git ls-files`), with a working-tree
   fallback, and a regression test proves an untracked build artifact changes nothing.
2. The no-egress tests assert `network_isolation == "netns"`; ubuntu-24.04 runners restrict unprivileged user
   namespaces, so `unshare -rn` failed and isolation degraded to `none`. The backend job now clears
   `apparmor_restrict_unprivileged_userns` and proves `unshare -rn true` succeeds before running, so the
   assertion stays strict instead of being skipped.

## Still open (deliberately not claimed as done)

- **Stage 2 / P0-R04**: the 375 existing mirrors are still unverified (`pinned_commit_present: null`), the
  lockfile still carries the new `fsck` command as the "check" for mirrors it never ran on, the three failed
  submodules remain `dependencies_analyzed`, and LFS/submodule/byte accounting is unfixed. All of it needs the
  mirror store, which is not reachable from this environment.
- **R04-B / R04-C**: unsupported submodule URL forms are still dropped from the gate, and an LFS fetch failure
  still does not block the import state.
- **R03 remainder**: the 7 medium/low confidence identity decisions stay `pending_review` by design; nothing is
  merged or relabelled as the same upstream.
- **P0-R06**: the rejected/unavailable/archived review with the overlapping-bucket rules has not been started.
- **Branch protection and the Pull Request**: repository admin work, not a code change.
