# ADR-0002: Modular monolith core

Status: Accepted (phase 1)

Decision & reason: Core is one FastAPI process split into packages under backend/app/<section>. Reason: 1000+ tools do not justify 1000 services; module boundaries via app/contracts.

Consequences: revisit at phase review; superseding ADRs must reference this one.
