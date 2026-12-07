# Component Interactions
| From | To | Via |
|---|---|---|
| frontend | api_gateway | HTTP /api/v1, SSE for task_monitoring |
| api_gateway | authentication/authorization | FastAPI dependencies |
| orchestrator | workflow_engine, dependency_execution | in-process calls |
| job_dispatcher | task_queue_manager | Redis Streams (TaskEnvelope) |
| tool_worker | tool_execution_manager -> integrations adapter -> runtime driver | contracts.adapter |
| runtime | network_manager / network_access_policies | proxy + docker network |
| tool_worker | result_routing | ResultEnvelope |
| result_routing | tool_results_storage, data.ingestion | in-process |
| data pipeline | intelligence.entity_management, graph_engine | contracts.entities |
| all | event_management -> audit_logging, system_notifications | DomainEvent |
| secrets_manager | tool_execution_manager | secret refs resolved in worker memory only |
