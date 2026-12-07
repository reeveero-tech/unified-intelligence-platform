# Backup and Recovery
Backup (storage/backup_system.py): pg_dump (custom format) + tar of data/files, data/evidence + encrypted secrets export + backup manifest with sha256 of each part.
Master key escrowed separately (never in the same archive). collection/ is reproducible from source-index + pinned commits, but mirrors are backed up too to survive upstream deletion.
Recovery (storage/recovery_system.py): restore DB, files, verify hashes, re-run tool health checks.
