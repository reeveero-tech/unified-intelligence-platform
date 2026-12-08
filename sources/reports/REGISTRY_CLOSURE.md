# Registry closure — every source has one decision

Generated 2026-12-08T05:52:46Z from `sources/index/registry.json` + per-project evidence.
Total canonical sources: **1067**. Decisions sum to **1067**.

| Decision | Count | Meaning |
|---|---|---|
| `eligible_queued` | 594 | active repository with an acceptable license that fits the storage budget; waiting in the import queue with a stated priority |
| `imported_unbuildable` | 374 | mirror recorded and integrity-checked, but build/install failed or has no supported method (reason in `reason`) |
| `needs_upstream_resolution` | 13 | the recorded URL is not a repository, returns 404/unavailable, or the upstream state is unverified |
| `rejected_policy` | 76 | restricted license, archived upstream, or a source the platform must not execute |
| `runnable` | 2 | mirrored at a pinned commit, built/installed, manifest with an adapter, and a recorded verified run |
| `unsupported_source_type` | 8 | a real source (API, container image, package index, service) with no adapter for its type yet |

## Import queue (eligible, highest priority first)

| Source | License | Decision reason |
|---|---|---|
| `github.com/0x4m4/hexstrike-ai` | MIT | active repo, license MIT; import queue priority high |
| `github.com/0xayb3rk/torscraper` | MIT | active repo, license MIT; import queue priority high |
| `github.com/0xinfection/tidos-framework` | AGPL-3.0 | active repo, license AGPL-3.0; import queue priority high |
| `github.com/0xjacky/nginx-ui` | AGPL-3.0 | active repo, license AGPL-3.0; import queue priority high |
| `github.com/0xmassi/webclaw` | AGPL-3.0 | active repo, license AGPL-3.0; import queue priority high |
| `github.com/1panel-dev/maxkb` | AGPL-3.0 | active repo, license AGPL-3.0; import queue priority high |
| `github.com/6abd/horus` | AGPL-3.0 | active repo, license AGPL-3.0; import queue priority high |
| `github.com/abrignoni/ileapp` | MIT | active repo, license MIT; import queue priority high |
| `github.com/activepieces/activepieces` | MIT | active repo, license MIT; import queue priority high |
| `github.com/adithya-s-k/omniparse` | AGPL-3.0 | active repo, license AGPL-3.0; import queue priority high |
| `github.com/aegisceo/phone-osint-framework` | MIT | active repo, license MIT; import queue priority high |
| `github.com/agentdeskai/browser-tools-mcp` | MIT | active repo, license MIT; import queue priority high |
| `github.com/agents365-ai/drawio-skill` | MIT | active repo, license MIT; import queue priority high |
| `github.com/ahmadhassan-bted/noria` | MIT | active repo, license MIT; import queue priority high |
| `github.com/ahmadhassan-bted/silentsniffer` | MIT | active repo, license MIT; import queue priority high |
| `github.com/ahmia/ahmia-crawler` | BSD-3-Clause | active repo, license BSD-3-Clause; import queue priority high |
| `github.com/aim-uofa/adelaidet` | BSD-2-Clause | active repo, license BSD-2-Clause; import queue priority high |
| `github.com/al-255/awesome-camera-hacking` | MIT | active repo, license MIT; import queue priority high |
| `github.com/alectrocute/ipcrawl` | MIT | active repo, license MIT; import queue priority high |
| `github.com/alexx-cyber3/numberinfo` | LGPL-2.1 | active repo, license LGPL-2.1; import queue priority high |
| `github.com/alirezamika/autoscraper` | MIT | active repo, license MIT; import queue priority high |
| `github.com/all-hands-ai/openhands` | MIT | active repo, license MIT; import queue priority high |
| `github.com/alpkeskin/mosint` | MIT | active repo, license MIT; import queue priority high |
| `github.com/anakin-inc/anakin` | AGPL-3.0 | active repo, license AGPL-3.0; import queue priority high |
| `github.com/andrewrathbun/dfirartifactmuseum` | MIT | active repo, license MIT; import queue priority high |
| `github.com/andrewrathbun/dfirmindmaps` | MIT | active repo, license MIT; import queue priority high |
| `github.com/anoncatalyst/ominis-osint` | MIT | active repo, license MIT; import queue priority high |
| `github.com/anssi-fr/adtimeline` | AGPL-3.0 | active repo, license AGPL-3.0; import queue priority high |
| `github.com/apache/airflow` | Apache-2.0 | active repo, license Apache-2.0; import queue priority high |
| `github.com/apache/beam` | Apache-2.0 | active repo, license Apache-2.0; import queue priority high |
| `github.com/apache/camel` | Apache-2.0 | active repo, license Apache-2.0; import queue priority high |
| `github.com/apache/flink` | Apache-2.0 | active repo, license Apache-2.0; import queue priority high |
| `github.com/apache/kafka` | Apache-2.0 | active repo, license Apache-2.0; import queue priority high |
| `github.com/apache/nifi` | Apache-2.0 | active repo, license Apache-2.0; import queue priority high |
| `github.com/apache/nutch` | Apache-2.0 | active repo, license Apache-2.0; import queue priority high |
| `github.com/apache/spark` | Apache-2.0 | active repo, license Apache-2.0; import queue priority high |
| `github.com/apache/superset` | Apache-2.0 | active repo, license Apache-2.0; import queue priority high |
| `github.com/apache/tika` | Apache-2.0 | active repo, license Apache-2.0; import queue priority high |
| `github.com/apify/crawlee-python` | Apache-2.0 | active repo, license Apache-2.0; import queue priority high |
| `github.com/apurvsinghgautam/robin` | MIT | active repo, license MIT; import queue priority high |

200 shown of 594 eligible sources; full list in `REGISTRY_CLOSURE.csv`.
