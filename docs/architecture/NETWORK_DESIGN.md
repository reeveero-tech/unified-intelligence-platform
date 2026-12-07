# Network Design
All outbound traffic goes through network_manager policies. Modes: offline (no egress), online, local_first (default: egress only when a task requires it).
Per-tool allowlists from manifest `network.declared_destinations`; evidence level recorded (unknown/code_review/observed_traffic/documentation) - no assumption about telemetry without proof.
Every request logged in `network_requests` (tool, destination, bytes, allowed). Containers run on per-policy Docker networks routed through an egress proxy (proxy_configuration). DNS settings via dns_configuration.
