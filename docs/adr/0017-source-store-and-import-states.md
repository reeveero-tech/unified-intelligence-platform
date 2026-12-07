# ADR-0017: Independent source store and separated import / preparation / execution states

Status: accepted (2026-12-07)

Upstream projects are kept as independent `git clone --mirror` repositories in `collection/_store/<host>/<owner>/<repo>.git`
(full history, branches, tags; submodules mirrored as their own repositories; LFS objects fetched). They are never
merged into the UIP repository, never modified, and pinned by the commit recorded in `sources/index/registry.json`.
The store is git-ignored and is fully reproducible from the registry pins. Updating = `git remote update` + compare.

Lifecycle states are separate and monotonic: discovered → validated → imported → license_verified →
dependencies_analyzed → adapter_created → manifest_validated → runtime_prepared → integration_tested → ready, with
rejected / needs_review as exits. Import never executes repository code: install/build hooks are only flagged.
Runtime preparation (dependency install/build) happens only inside the hardened runner (not yet available), after
review, per the tool's trust level. Until then imported projects are `trust=untrusted` and the tool worker refuses them.
