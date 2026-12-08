# Import run records

One JSON file per `scripts/import_tool.py` execution: `sources/runs/<run_id>.json`.

A record is written **when the run starts** (`status: "running"`) and rewritten when it finishes, so even a killed or
out-of-disk run leaves evidence of the exact arguments, code commit and starting capacity that produced the states
in `sources/index/registry.json`. Without this, nobody can tell which run wrote `needs_review` on a project.

Fields: `run_id`, `status`, `started_at`, `finished_at`, `importer_commit_sha`, `arguments` (batch size, max batches,
per-repo MB cap, workers, `--only`), `source_index_sha256`, `pending_at_start`, `processed`, `remaining`,
`free_gb_at_start`, `free_gb_at_end`, `store_mb_at_end`.

These files are machine-generated data, not hand-written documentation, which is why the `runs` directory is excluded
from the per-file `.md` sidecar convention in `tests/structural/test_headers.py` (the same exemption already applied to
`licenses/` and `registry/projects/`).
