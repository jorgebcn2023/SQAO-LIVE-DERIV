---
name: sqao-backtesting
description: "Run reproducible SQAO historical strategy tests with BUY and SELL separated, causal signals, no lookahead, documented costs, and chronological walk-forward/out-of-sample partitions. Use for backtesting or parameter evaluation."
---
# SQAO Backtesting

## Preconditions
Data Integrity PASS; exact symbol/timeframe/source and sample boundaries; frozen entry/exit/stop/target rules. Without documented costs, report gross results only and mark net expectancy unavailable.

## Procedure
1. Freeze strategy rules and parameter ranges before testing.
2. Test BUY and SELL separately.
3. Generate signals only from information available at decision time.
4. Model fills at the next realistically available price; no same-close fills without a defensible execution model.
5. Include spread, commission, slippage, and other costs only when documented.
6. Prevent lookahead, timestamp leakage, duplicate trades, overlapping positions, and survivorship bias.
7. Split development, validation, walk-forward, and untouched OOS chronologically.
8. Never optimize against final OOS data. Log parameter combinations to expose multiple testing.
9. Retain losing trades and report exclusions.

## Metrics
Trade count, win rate, average win/loss, expectancy in points and R, profit factor, max drawdown, exposure, losing streaks, and gross/net performance separately for BUY and SELL.

## OCR restriction
Screenshot-derived bars require PROVISIONAL_OCR_BACKTEST labelling and uncertainty sensitivity analysis.

## Output
Frozen strategy specification, dataset fingerprint, splits, cost ledger, trade ledger, directional metrics, parameter log, limitations.

## Do not fire
Chart interpretation or live execution.

## Overlap
Statistical Validation assesses this skill's trade ledger.
