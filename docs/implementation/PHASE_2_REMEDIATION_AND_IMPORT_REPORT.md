# Phase 2 — Remediation and source import report

Date: 2026-12-07. Inputs: `docs/audit/INDEPENDENT_REVIEW_2026-12-07.md`, `sources/lists/list-600-projects.md`.
Every number below comes from files produced by the scripts in this repository; nothing is estimated.

## 0. Inputs actually received
Only **one** project list was received (600 entries). The brief mentions 800 projects and a second, user-collected
list; that second list was **not attached**, so the target cannot be 800 from the received data. No projects were
invented to fill the gap. Adding the missing list = drop it into `sources/lists/` and re-run the pipeline (section 9).

## 1. State before this phase
Phase 1 (see `PHASE_1_IMPLEMENTATION_REPORT.md`): single-task execution path, 24-table schema, queue/worker/recovery,
4 UI pages. The independent review listed the gaps addressed below.

## 2. Review findings — what was fixed (verified in code + tests)
| Finding | Fix | Test (run) |
|---|---|---|
| C: output read fully into memory before truncation | `runtime/base.py` streams stdout/stderr in 64 KiB chunks, keeps ≤ max_output_bytes, drains the rest | `test_large_output_is_streamed_with_bounded_memory` (400 MiB output, parent RSS growth < 64 MiB), `test_child_never_blocks_on_full_pipe_stderr` |
| D: fallback to platform Python | `python_runtime.py`: only `trust=builtin` may use platform interpreter; others → `RuntimeEnvironmentMissing` → task refused `runtime_unavailable` | `test_non_builtin_python_tool_without_venv_is_refused` |
| F: limits | added RLIMIT_NPROC, RLIMIT_FSIZE (manifest `max_processes`, `disk_mb`) | runtime tests |
| F: seccomp=unconfined on all backends | removed. All backends: `cap_drop: ALL`, `no-new-privileges`, Docker default seccomp. tool-worker only: `config/seccomp/tool-worker.json` = Docker default + unshare/setns/clone | in running containers: `Seccomp: 2` (filter active), `CapEff: 0`, no `/var/run/docker.sock`, `unshare -rn true` OK |
| H: worker_lost retried regardless of manifest | scheduler uses `retry_manager.decide(manifest.retry, "worker_lost", …)` | `test_retry_policy_is_manifest_driven` (4 cases) + existing recovery tests |
| B: no workflow engine | `orchestration/workflow_engine.py` + `manifests/schema/workflow.schema.json`: DAG, parallel up to max_parallel, fan-out/fan-in, `when`, approvals (awaiting_approval → approve/reject), pause/resume, atomic checkpoints, per-step events, retries, failure policy | `tests/unit/test_workflow_engine.py` (4 tests) |
| E: network decisions not enforced/logged | `network/egress_proxy.py`: deny-by-default per-task allowlist, 407 without grant, 403 outside allowlist, every decision → sink with task/tool/project/user; `network_request_logging.db_sink` writes `network_requests` | `tests/unit/test_egress_proxy.py` |
| I: contradictory docs | README rewritten, roadmap status banner, old audit marked HISTORICAL | — |
| CI missing | `.github/workflows/ci.yml` (backend+PG+Redis, frontend build+vitest, compose build+ready) | not yet executed on GitHub (first run happens on push) |

## 3. Not fixed — still open (honest list)
- **Hardened runner for untrusted code** (gVisor/Firecracker/rootless sandbox) — not built. Consequence: imported projects stay `trust=untrusted` and are refused by the worker. **No imported external project is runnable.**
- Egress proxy is a tested component but **not yet wired** as the only route out of the tool's network namespace; tools needing internet still get unrestricted egress when allowed (unchanged from phase 1).
- Secrets: no API/CLI for CRUD, no per-project/tool scope, no rotation/re-wrap; `UIP_MASTER_KEY` still in all backend containers (config loader requires it).
- Workflow engine persists checkpoints to files; no PostgreSQL persistence, API routes or UI yet; production executor (submit UIP task and await) not wired.
- Retry tests for DB outage / Redis outage / duplicate delivery: existing Phase-1 tests cover Redis-at-submit loss, lease expiry and reclaim; DB-outage test not added.
- Dependency vulnerability scanning (OSV) not run; dependency installation not done for any project (by design until the runner exists).
- Container-level `mem_limit`/`pids_limit` could not be applied on this host (cgroup v2 threaded mode in the nested sandbox); `docker-compose.nocgroup.yml` was used **only** here. Per-process rlimits still applied.
- 12 of 16 UI pages remain disabled; no UI for the source registry yet.

## 4. Files created / changed
Created: `scripts/index_sources.py`, `scripts/validate_sources.py`, `scripts/import_tool.py` (rewritten from spec),
`scripts/classify_projects.py`, `scripts/import_report.py`, `config/taxonomy.json`, `config/seccomp/tool-worker.json`,
`backend/app/network/egress_proxy.py`, `backend/app/network/network_request_logging.py` (was stub),
`backend/app/orchestration/workflow_engine.py` (was stub), `manifests/schema/workflow.schema.json`,
`tests/unit/*` (3 files), `.github/workflows/ci.yml`, `docker-compose.nocgroup.yml`, `docs/adr/0017-…`, this report,
`sources/lists/list-600-projects.md`, `sources/index/*`, `sources/reports/*`, `sources/registry/projects/*` (600), `sources/licenses/*` (373).
Changed: `runtime/base.py`, `runtime/python_runtime.py`, `contracts/adapter.py`, `tools/tool_execution_manager.py`,
`orchestration/retry_manager.py`, `workers/scheduler_worker/main.py`, `docker-compose.yml`, `.gitignore`, README, roadmap, old audit, structural test excludes.

## 5. Tests actually run (this host: Python 3.14, PostgreSQL 18 on :5499, Redis on :6399)
```
PYTHONPATH=backend:. python -m pytest tests/structural tests/unit tests/integration -q
```
Result: see section 5a (appended by the run). Earlier run in this phase: `tests/unit tests/integration` → **58 passed**.
Frontend tests were not re-run in this phase (no frontend change).

## 6. Docker
`docker compose build` → EXIT 0 (all images). `docker compose up -d` (+ nocgroup override for tool-worker on this host):
postgres/redis/api healthy, workers running, `GET /ready` via nginx → `{"ready":true, database ok, migrations ok, redis ok}`.
End-to-end via API in containers: login → project → task `uip.demo.echo` → **succeeded, attempt 1**, result + provenance stored.

## 7. Import numbers (from `sources/reports/import_summary.json`)
| Metric | Count |
|---|---|
| Entries in received sources | 600 |
| Unique after dedup | 600 (duplicates: 0) |
| Renamed/transferred upstream (followed) | 15 |
| Reachable | 582 |
| Unavailable (404 / deleted / private) | 17 |
| Not a repository URL | 1 |
| Archived upstream | 11 |
| License verified from a license file (SPDX) | 544 |
| License unclear (no file / unrecognized / unknown) | 52 |
| Restricted / source-available license | 4 |
| **Actually imported (full mirror, history+tags, fsck OK)** | **373** (~39.6 GB) |
| …of which license-verified and dependency-analyzed | 348 |
| Deferred: repo > 300 MB cap on this host | 99 |
| Deferred: host disk reserve reached | 109 |
| Rejected (unavailable / not a repo) | 18 |
| Install/build hooks flagged (never executed) | 155 |
| Secret-like strings found (locations only) | 42 |
| Projects using Git LFS / with submodules | 5 / 35 |
| Manifests validated (external) | 0 |
| Adapters created (external) | 0 |
| Passed integration tests (external) | 0 |
| Ready to run (external) | 0 |

Why the last four are 0: every imported project is untrusted third-party code; running it (even to generate a
health check) requires the hardened runner, which does not exist yet. Writing manifests/adapters that cannot be
executed would be exactly the "formal-only" artefacts the brief forbids.

## 8. Lists
### Rejected
- github.com/aff4/afflib — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- github.com/bitdefender/drakvuf — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- github.com/darthnull/iosbackup — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- github.com/freedesktop/poppler — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- github.com/greatexpectations/great_expectations — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- github.com/guymager/guymager — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- github.com/keydet89/regripper — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- github.com/lgandx/coercer — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- github.com/lookyloo/hashlookup — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- github.com/lookyloo/passivedns — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- github.com/nickelc/android-platform-tools — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- github.com/onvif/onvif-device-manager — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- github.com/preludeorg/labs — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- github.com/quarkslab/quarklysis — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- github.com/rogerbinns/nmon — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- github.com/rootkit-hunter/rootkit_hunter — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- github.com/shinobi-systems/shinobi — upstream unavailable: git ls-remote failed: fatal: could not read Username for 'https://github.com': terminal prompts disabled
- gnu.org/software/ddrescue — upstream not_a_git_repository_url: URL is a project homepage, not a repository; upstream source location must be resolved manually
### Renamed / transferred upstream
- github.com/504ensicslabs/lime → github.com/jtsylve/LiME
- github.com/all-hands-ai/openhands → github.com/OpenHands/OpenHands
- github.com/dbt-labs/dbt-core → github.com/dbt-labs/dbt
- github.com/encode/starlette → github.com/Kludex/starlette
- github.com/explodinggradients/ragas → github.com/vibrantlabsai/ragas
- github.com/falco-talon/falco-talon → github.com/falcosecurity/falco-talon
- github.com/giskard-ai/giskard → github.com/Giskard-AI/giskard-oss
- github.com/iterative/dvc → github.com/treeverse/dvc
- github.com/jlowin/fastmcp → github.com/PrefectHQ/fastmcp
- github.com/microsoft/sysmonforlinux → github.com/microsoft/Sysmon-Linux
- github.com/mitre/caldera → github.com/apache/caldera
- github.com/opendronemap/webodm → github.com/WebODM/WebODM
- github.com/quark-engine/quark-engine → github.com/ev-flow/quark-engine
- github.com/rustscan/rustscan → github.com/bee-san/RustScan
- github.com/shroudedcode/apk-mitm → github.com/niklashigi/apk-mitm
### Restricted licenses
github.com/airbytehq/airbyte ['Elastic-2.0'], github.com/arize-ai/phoenix ['Elastic-2.0'], github.com/hashicorp/packer ['BUSL-1.1'], github.com/security-onion-solutions/securityonion ['Elastic-2.0']
### Imported but license needs review
abusech/malwarebazaar (no_license_file), andresriancho/w3af (no_license_file), arachni/arachni (unrecognized), capstone-engine/capstone (no_license_file), comodosecurity/openedr (unrecognized), didierstevens/didierstevenssuite (no_license_file), frida/frida (unrecognized), gallopsled/pwntools (no_license_file), gitleaks/gitleaks-action (unrecognized), hashicorp/packer (restricted), libimobiledevice/usbmuxd (no_license_file), librosa/librosa (unrecognized), magentron/chkrootkit (no_license_file), maurosoria/dirsearch (no_license_file), microsoft/autogen (unrecognized), mpv-player/mpv (no_license_file), muckrock/documentcloud (no_license_file), osquery/osquery (unrecognized), p0f/p0f (no_license_file), phpipam/phpipam (no_license_file), rabbitmq/rabbitmq-server (unrecognized), radareorg/radare2 (unrecognized), rednaga/apkid (no_license_file), rfxn/linux-malware-detect (no_license_file), security-onion-solutions/securityonion (restricted)
### Deferred by the 300 MB per-repo cap (need larger storage)
abrignoni/ileapp, airbytehq/airbyte, all-hands-ai/openhands, apache/airflow, apache/beam, apache/camel, apache/flink, apache/kafka, apache/nifi, apache/spark, apache/superset, apache/tika, aquasecurity/trivy, arize-ai/phoenix, berriai/litellm, cacti/cacti, cesiumgs/cesium, checkmk/checkmk, clickhouse/clickhouse, cline/cline, continuedev/continue, crewaiinc/crewai, dagster-io/dagster, datahub-project/datahub, deepset-ai/haystack, docling-project/docling, duckdb/duckdb, erocarrera/pefile, exadel-inc/compreface, ffmpeg/ffmpeg, fleetdm/fleet, geoserver/geoserver, ggml-org/llama.cpp, grafana/grafana, grafana/loki, gstreamer/gstreamer, huggingface/transformers, ibotpeaches/apktool, icij/datashare, jupyterlab/jupyterlab, kde/kdenlive, kubernetes/kubernetes, langchain-ai/langchain, langchain-ai/langgraph, librenms/librenms, maplibre/maplibre-gl-js, maplibre/maplibre-native, metabase/metabase, micmacign/micmac, mindee/doctr, mlflow/mlflow, mobsf/mobile-security-framework-mobsf, nationalsecurityagency/ghidra, nautobot/nautobot, netdata/netdata, ntop/ntopng, open-metadata/openmetadata, open-policy-agent/opa, open-telemetry/opentelemetry-collector-contrib, open-webui/open-webui, opencti-platform/connectors, opencti-platform/opencti, opencv/opencv, opennms/opennms, openrefine/openrefine, opensearch-project/opensearch, opensearch-project/opensearch-dashboards, openshot/openshot-qt, orfeotoolbox/otb, osgeo/gdal, paddlepaddle/paddleocr, postgis/postgis, postgres/postgres, promptfoo/promptfoo, prowler-cloud/prowler, pulumi/pulumi, pydantic/pydantic, pymupdf/pymupdf, qgis/qgis, redcanaryco/atomic-red-team, roocodeinc/roo-code, run-llama/llama_index, saltstack/salt, samugit83/redamon, sentinel-hub/eo-learn, sgl-project/sglang, sharpai/deepcamera, sleuthkit/autopsy, specterops/bloodhound, sqlite/sqlite, tinyhumansai/openhuman, videolan/vlc, visgl/deck.gl, vladmandic/human, vllm-project/vllm, wazuh/wazuh, wireshark/wireshark, ytisf/thezoo, zabbix/zabbix
### Deferred by host disk (≈64 GB host exhausted)
shapely/shapely, shelpuk-ai-technology-consulting/kindly-web-search-mcp-server, shroudedcode/apk-mitm, shuffle/shuffle, sigmahq/sigma, sigmahq/sigma-cli, simplifaisoul/osiris, simsong/bulk_extractor, sjkim1127/reversecore_mcp, sk-cert/taranis-ng, skylot/jadx, sleuthkit/scalpel, sleuthkit/sleuthkit, smarks26/digital-research-skills, snakers4/silero-vad, snort3/snort3, socai-io/jev-social, socai-io/socai, sosintops/claudii-exploratores, soxoj/claude-osint-deploy, soxoj/commipiste, soxoj/gitcolombo, soxoj/kronikier, soxoj/sharetrace, speechbrain/speechbrain, spences10/mcp-omnisearch, spinkham/skipfish, spix0r/robofinder, spupuz/vibenvr, spyboy-productions/cloakquest3r, sqlmapproject/sqlmap, stac-utils/pystac-client, stackstorm/st2, stamparm/maltrail, stanfordnlp/dspy, steel-dev/steel-browser, sullo/nikto, swe-agent/swe-agent, sylphxai/anymd, tanaikech/goris, tavily-ai/tavily-mcp, temporalio/temporal, tesseract-ocr/tesseract, testssl/testssl.sh, the-tcpdump-group/tcpdump, thehive-project/cortex, thehive-project/thehive, thetechrobo/discord-urls-extractor, threatrecall/zettelforge, thumpersecure/telespot, thumpersecure/telespotter, toblerity/fiona, tolboy/telegram-mcp-tdlib, topdu/openocr, transilienceai/communitytools, trufflesecurity/trufflehog, tyrrrz/discordchatexporter, u14app/deep-research, unclecode/crawl4ai, unicorn-engine/unicorn, unionai-oss/pandera, unstructured-io/unstructured, uphiago/recon-skills, upx/upx, urchade/gliner, useosint/skills, velocidex/velociraptor, vidithq/vidit, virustotal/yara, virustotal/yara-x, vitaly-kamluk/bitscout, vladkens/twscrape, volatilityfoundation/volatility3, vorota-ai/shodan-mcp, w0h1v/mcp-shodan, w0h1v/mcp-virustotal, wapiti-scanner/wapiti, wazuh/wazuh-ruleset, webrecorder/archiveweb.page, webrecorder/browsertrix, webrecorder/browsertrix-crawler, webrecorder/pywb, webrecorder/replayweb.page, werwolv/imhex, wheattoast11/openrouter-deep-research-mcp, withsecurelabs/chainsaw, x64dbg/x64dbg, xemle/home-gallery, xmendez/wfuzz, xunhe730/zotpilot, y0oshi/project-eyes-on, yamato-security/hayabusa, yamato-security/hayabusa-rules, yamato-security/wela, yara-rules/rules, yeti-platform/yeti, yogeshojha/rengine, yogsoth-ai/de-anthropocentric-research-engine, zapdos-labs/unblink, zaproxy/zaproxy, zeek/zeek, zmap/zgrab2, zmap/zmap, zoharbabin/web-researcher-mcp, zoneminder/zoneminder, zongmin-yu/semantic-scholar-skills, guardianproject/proofmode/proofmode-android, opendata.ch/openparldatach/web-archive, varg.alejandro25/amanu

Per-project records: `sources/registry/projects/<id>.json`; table: `sources/reports/projects.csv`.

## 9. Resume / extend
1. Put new or missing lists (e.g. the second list) in `sources/lists/*.md` (`N. [Name](url)` or bare URLs).
2. `python scripts/index_sources.py && python scripts/validate_sources.py` (skips already-validated ids).
3. On a host with ≥ 200 GB: `python scripts/import_tool.py --max-repo-mb 25000 --max-batches 40 --batch-size 25 --workers 8`
   — completed projects are skipped; deferred ones are retried; partial clones are discarded and redone.
4. `python scripts/classify_projects.py && python scripts/import_report.py`.
Mirrors are not committed (155 GB upstream total); they are reproducible from the pinned commits in the registry.

## 10. Risks
Running any imported tool is blocked by design until the runner exists; license review needed for 56 projects;
42 repos contain secret-like strings (often test fixtures) — not values, only locations, were recorded;
keyword taxonomy is a first pass (10 uncategorized) and should be reviewed.

## 5a. Final test run (2026-12-07)
```
$ PYTHONPATH=backend:. python -m pytest tests/structural tests/unit tests/integration -q
................................................................         [100%]
64 passed in 39.59s
```
6 structural + 13 unit + 45 integration.
