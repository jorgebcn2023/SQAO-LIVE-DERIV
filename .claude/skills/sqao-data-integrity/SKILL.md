---
name: sqao-data-integrity
description: "Validate SQAO OHLC inputs for symbol identity, timeframe coverage, timestamps, duplicates, gaps, candle closure, OHLC consistency, freshness, synchronization, and provenance. Use before analysis of OCR or API market data."
---
# SQAO Data Integrity

## Required metadata
Instrument and exact symbol; source and data mode; timeframe; timestamp convention/timezone; retrieval time; latest candle; closed/forming status; price precision when known.

## Checks
1. Resolve symbol from authoritative evidence; ambiguity is FAIL.
2. Check requested timeframe coverage. Standard set: D1/H4/H1/M15/M5/M1.
3. Check timestamp order, duplicates, missing intervals, nulls, malformed rows, and numeric types.
4. Enforce high >= max(open, close), low <= min(open, close), high >= low.
5. Exclude still-forming candles from confirmed calculations.
6. Apply configured freshness limits; if unavailable, report threshold unspecified.
7. Assess cross-timeframe alignment; do not claim separate snapshots are synchronized.
8. Preserve source rows; never invent or interpolate prices.
9. Record rejected rows, exclusions, repairs, and assumptions.

## Provenance
Keep API_RAW, VISUAL_RAW, OCR_ESTIMATE, DERIVED, and INFERENCE distinct. HYBRID requires field-level lineage and never overwrites sources.

## Output
PASS/WARN/FAIL per check, duplicate/gap/rejection counts, freshness, synchronization, provenance, and machine-readable result. FAIL blocks candidate generation.

## Do not fire
Trend interpretation, indicator calculations, or entry-level inference.

## Overlap
Visual OCR extracts images; this skill validates the resulting dataset.
