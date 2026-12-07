# Security Design
- AuthN: local accounts, argon2 hashes, opaque session tokens (hashed in DB).
- AuthZ: RBAC scoped by project; execution_permissions gate which tools/secrets a user may use.
- Secrets: envelope encryption (security/encryption_manager.py, key_management.py); manifests list secret NAMES only; values resolved in worker memory at execution.
- No plaintext credentials in repo: `.env` ignored, `scripts/scan_secrets.py` for imported sources.
- Isolation: Docker per tool by default, read-only collection mount, resource limits.
- Audit: hash-chained audit_log + security_audit events.
