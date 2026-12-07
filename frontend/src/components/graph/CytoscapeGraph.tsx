/**
 * Component: CytoscapeGraph - renders nodes/edges from intelligence.graph_engine (Cytoscape JSON).
 * Develop: layouts (cose, breadthfirst), expand-neighborhood on click, styling per entity type.
 * Dependencies: cytoscape. Tests: renders given elements; click emits node id.
 */
export interface GraphElements { nodes: { data: { id: string; label: string; type: string } }[]; edges: { data: { id: string; source: string; target: string; type: string } }[] }
