"""
Script: index_sources
Purpose: Parse sources/input-sources.md, normalize URLs (lowercase host, strip .git/trailing slash), classify source type by URL pattern + registry lookups, detect duplicates, write sources/source-index.json. Unverifiable facts left null.
Status: SPECIFICATION ONLY (generate_file_map logic currently lives in the phase-1 generator).
Tests: tests/unit/scripts/test_index_sources.py
"""
