# ADR-0003: Separate worker processes

Status: Accepted (phase 1)

Decision & reason: Tool execution, scheduling and long-running services run in workers/ processes. Reason: isolation of untrusted tool code and crash containment.

Consequences: revisit at phase review; superseding ADRs must reference this one.
