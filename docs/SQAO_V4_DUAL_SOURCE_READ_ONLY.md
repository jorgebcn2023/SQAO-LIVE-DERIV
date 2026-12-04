# SQAO V4.0 — Dual-source market-data integration (READ ONLY)

## Status

This branch is an integration candidate, not a production release. It closes a symbol-selection safety gap, adds six-timeframe local OHLC validation, and adds regression tests. It does **not** claim that the local Render OHLC cache is already the primary source or that a source failover has been deployed.

## Current verified repository behavior

- `API/app.py` exposes GET-only market-data routes and resolves Step Index symbols against Deriv active symbols.
- `GET /market/ohlc` currently requests completed candles directly from Deriv's public WebSocket.
- The background `CONNECTOR/deriv_live.py` also connects to Deriv's public WebSocket, seeds closed OHLC CSV files and maintains tick-derived candles for D1/H4/H1/M15/M5/M1.
- The background analysis loader now retains validated D1 candles as context alongside H4/H1/M15/M5/M1. The canonical v2.3 trigger still consumes its five supported frames (H4/H1/M15/M5/M1); D1 is not falsely passed into that detector.
- `GET /health` reports the local connector task and per-timeframe CSV freshness.
- These are two access paths to Deriv data, not yet two independent market-data providers. The local CSV cache is not currently selected as the primary response source by `GET /market/ohlc`.

## Change in this branch

The connector's `autodetect_symbol()` previously returned the first Step Index candidate if multiple candidates were active and no preference matched. That could silently bind the analysis to an unintended instrument.

The new behavior:
1. Deduplicates candidates by exact symbol identifier.
2. Accepts a single unique active Step Index symbol.
3. Accepts multiple candidates only when `DERIV_STEP_NAME` selects exactly one.
4. Raises an explicit ambiguity error when zero or multiple matches remain.
5. Never silently selects the first candidate.

Regression coverage is in `CONNECTOR/test_step_index_symbol_resolution.py` and `CONNECTOR/test_mtf_frame_integrity.py`. Both test suites are added to the GitHub Actions workflow. The six-timeframe loader rejects forming/future candles, non-finite values and invalid OHLC geometry, and prevents duplicate epochs from silently overwriting a previously accepted candle.

## Required V4 dual-source design

The intended topology is:

1. **Primary: Render local completed-OHLC cache.** Read only validated CSV records produced by the persistent connector. Require a single resolved symbol, closed-candle timestamps, monotonic epochs, valid OHLC geometry, sufficient row count and per-timeframe freshness.
2. **Fallback: Deriv public market-data WebSocket.** Use only when the primary cache fails validation. Resolve the exact active Step Index symbol again and retrieve closed candles. Do not mix bars from different symbols or silently concatenate sources.
3. **Reconciliation:** Compare symbol, timeframe, epoch coverage and overlapping OHLC values. Record source provenance and discrepancy metrics. Any unresolved symbol mismatch, candle conflict, stale frame, incomplete MTF set or clock-skew condition blocks the analysis.
4. **MTF gate:** Require D1/H4/H1/M15/M5/M1. Use closed candles only and a common snapshot timestamp. A missing or stale timeframe forces `NO_TRADE`.
5. **Decision safety:** `READ_ONLY=true`, `RESEARCH_ONLY=true`, `PAPER_ONLY=true`, `decision=NO_TRADE`, `execution_eligible=false`. Do not add order, account, proposal, buy, sell, modify or cancel endpoints.

## Deployment gates

Do not change the production Render service branch or trigger a production deploy until all of the following pass:

- GitHub Actions full test suite, including the new symbol-resolution regression tests.
- API route audit confirms GET-only market-data endpoints and no trading endpoints.
- Render health is `ok`, background connector is running, and all six required timeframes have fresh completed data.
- Primary cache test passes with valid local CSV data.
- Fallback test passes with Deriv public WebSocket while the primary cache is unavailable/stale.
- Reconciliation tests reject symbol mismatch, duplicate/non-monotonic epochs, malformed OHLC, stale data and cross-source candle conflicts.
- End-to-end response proves provenance for each timeframe and preserves the fail-closed decision contract.

A successful deploy of this branch alone must not be interpreted as completion of the dual-source failover. Production remains on its existing branch until the above acceptance gates are satisfied and the release is explicitly reviewed.
