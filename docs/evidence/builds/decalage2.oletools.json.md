# Build and verification evidence — decalage2.oletools

Written by `scripts/tool_lifecycle.py` on the executor host: pinned commit and `git fsck --full --strict` result,
mirror size and tree digest, install method and step log, entrypoint sha256, and the isolated `health_check` run
(`unshare -rn`) with exit code and stdout sha256. `scripts/registry_closure.py` reads this file to justify a
`runnable` decision for the matching source.
