"""
Component: ImageMetadataAnalysis  (intelligence/image_metadata_analysis)
Status: SPECIFICATION ONLY - no functional implementation yet (phase 1).

Purpose:
  Extracts EXIF/XMP metadata and hashes from images.

To be developed in this file:
  - EXIF extraction
  - Perceptual hashing

Inputs:  Image evidence
Outputs: Metadata records
Connects to: evidence_management
Dependencies: sqlalchemy, PostgreSQL full-text (tsvector), app.contracts.entities

Tests required (tests/unit/intelligence/test_image_metadata_analysis.py):
  - test_image_metadata_analysis: exif extraction
  - test_image_metadata_analysis: perceptual hashing
"""
from __future__ import annotations


class ImageMetadataAnalysis:
    """Implementation target for intelligence/image_metadata_analysis. Public methods will be added in phase 2 per spec above."""

    def __init__(self) -> None:
        raise NotImplementedError("intelligence/image_metadata_analysis is not implemented yet (phase 1 skeleton)")
