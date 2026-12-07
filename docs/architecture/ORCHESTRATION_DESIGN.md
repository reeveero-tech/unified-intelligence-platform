# Orchestration Design
## Task execution lifecycle (receive -> store)
```
1 UI/API RunRequest -> api_gateway -> authorization + execution_permissions
2 orchestrator: workflow_engine expands definition -> TaskGraph; runs/task_runs rows = pending
3 dependency_execution computes ready set -> job_dispatcher (parallel_execution_manager permits)
4 task_queue_manager XADD to stream uip:tasks:<runtime>  (state: queued)
5 tool_worker XREADGROUP -> state running -> secrets resolved -> tool_execution_manager
6 adapter.build_invocation -> runtime driver execute (isolation, network policy, timeout_manager)
7 adapter.parse_output -> ResultEnvelope; raw output -> tool_results_storage
8 result_routing -> data pipeline + bind outputs to downstream inputs; state succeeded/failed
9 retry_manager on failure -> retrying -> queued ; cancellation_manager on cancel
10 events: task.state_changed -> task_monitoring (UI), audit_log, notifications
```
States: see `backend/app/contracts/tasks.py` ALLOWED_TRANSITIONS.
