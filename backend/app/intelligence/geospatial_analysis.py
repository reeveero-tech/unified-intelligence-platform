"""
Component: GeospatialAnalysis  (intelligence/geospatial_analysis)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Location entities, bounding-box/radius queries (PostGIS deferred until needed).

To be developed in this file:
  - Lat/lon storage
  - Distance queries

Inputs:  Locations
Outputs: Geo results
Connects to: entity_management
Dependencies: sqlalchemy, PostgreSQL full-text (tsvector), app.contracts.entities

Tests required (tests/unit/intelligence/test_geospatial_analysis.py):
  - test_geospatial_analysis: lat/lon storage
  - test_geospatial_analysis: distance queries
"""
from __future__ import annotations


class GeospatialAnalysis:
    """Implementation target for intelligence/geospatial_analysis. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("intelligence/geospatial_analysis is not implemented yet (phase 1 skeleton)")
