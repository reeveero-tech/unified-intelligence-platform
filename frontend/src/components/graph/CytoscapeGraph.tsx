/**
 * Component: CytoscapeGraph - data contract for the Interactive Graph (phase 5). Status: CONTRACT ONLY.
 * Will render nodes/edges serialized by intelligence.graph_engine with Cytoscape.js (dependency added then).
 */
export interface GraphElements { nodes: { data: { id: string; label: string; type: string } }[]; edges: { data: { id: string; source: string; target: string; type: string } }[] }
