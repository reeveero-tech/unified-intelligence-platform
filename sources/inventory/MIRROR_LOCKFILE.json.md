# MIRROR_LOCKFILE.json

Lockfile schema for source mirrors, one entry per mirror recorded in `registry.json`. It carries the pinned commit,
whether that commit is present, the integrity check that was run, LFS/submodule counts, and the storage identity.

Every entry currently has `mirror_uri: null` and `durable: false` with a `not_durable_reason`: no artifact store
(S3/MinIO/object storage) is configured in this environment, so the mirrors exist only at the importing host's local
path. `durable_mirrors` is therefore `0`, and no restore test on a clean worker is possible yet.

Do not read this file as proof of delivery. It is the input the durable-store job must consume once an artifact
store exists: upload the bundle, record `mirror_uri`, compute `bundle_sha256` after LFS/submodules, and restore it
on a clean worker before setting `durable: true`.
