# Data Flow
```
ResultEnvelope -> data.ingestion (provenance stamp) -> normalization -> validation (-> quarantine)
  -> transformation -> entity_extraction -> deduplication -> entity_resolution -> relationship_detection
  -> PostgreSQL (entities, relationships, provenance, revisions) -> search_index / graph_engine / timeline_engine
Uploads & browser-extension pushes enter at data.ingestion too. Evidence files -> evidence_storage (sha256, write-once).
```
