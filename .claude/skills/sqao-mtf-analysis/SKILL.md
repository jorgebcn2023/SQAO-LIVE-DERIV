---
name: sqao-mtf-analysis
description: "Analyze SQAO regime, trend, structure, and timeframe alignment across D1, H4, H1, M15, M5, and M1 using validated timestamp-aware data. Use for multi-timeframe context or confluence analysis."
---
# SQAO Multi-Timeframe Analysis

## Preconditions
Run Data Integrity first. Require exact symbol, source lineage, and candle timestamps.

## Sequence
D1 broad regime; H4 intermediate structure; H1 operational bias; M15 setup and invalidation; M5 timing context for PAPER research; M1 microstructure confirmation, never a substitute for higher-timeframe context.

## Rules
1. Use closed candles for confirmed structure; label incomplete observations.
2. State last candle timestamp per timeframe.
3. Do not claim synchronization when capture times materially differ.
4. Classify trend, range, transition, or indeterminate; disclose conflicts.
5. Trace support, resistance, breakout, and swing levels to observed data and method.
6. Confluence is descriptive, not a calibrated probability unless separately validated.

## Output
Per timeframe: regime, structure, momentum, levels, timestamp, source, confidence, limitations; then cross-timeframe alignment and suitability for PAPER testing.

## Do not fire
OCR extraction, backtests, or sizing.

## Overlap
Consumes validated data and Quant features; does not repair source data.
