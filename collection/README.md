# collection/

Original projects, imported unmodified. Layout: `collection/<category>/<tool-id>/` containing the original source (git clone with full history, tags, LFS objects, submodules) plus, **outside** the original tree, `collection/<category>/<tool-id>.manifest.json` is NOT used - manifests live in `manifests/tools/<tool-id>.json`.

Rules:
- Never modify original files; any patch goes in `patches/<tool-id>/` with a README explaining why.
- Keep LICENSE files intact; license recorded in the manifest.
- Secrets found in sources are reported by `scripts/scan_secrets.py` and never committed in plaintext.
- No imports happen in phase 1.
