---
name: sqao-quant-engine
description: "Compute reproducible SQAO indicators from validated closed OHLC data, including EMA, RSI, MACD, Bollinger Bands, ATR, stochastic, ADX/DI, pivots, Fibonacci, and regime descriptors. Use for indicator calculations and derived features."
---
# SQAO Quant Engine

## Rules
- Record formula, parameters, smoothing, warm-up, source, timeframe, and calculation timestamp.
- Use closed candles for confirmed values.
- Never mix instruments, symbols, timeframes, or source modes.
- Do not promote screenshot readouts into API-derived features.
- Missing values remain unavailable; never guess or backfill.
- Distinguish descriptive indicators from predictive models.
- Do not optimize on the sample used for final performance claims.

## Feature set
EMA, RSI, MACD, Bollinger Bands, ATR, stochastic, ADX/DI, pivots, Fibonacci, volatility/range features, regime descriptors. Hurst, FFT, ARIMA, and advanced models require explicit methodology and separate validation.

## Numerical controls
Cross-check against an independent implementation or fixture. Test flat prices, insufficient history, missing candles, zero denominators, and gaps. State input fields and retain full precision until presentation.

## Output
Feature table with instrument, timeframe, last closed candle, feature, parameters, value, source lineage, and validation status.

## Do not fire
Statistical edge claims, strategy optimization, or final verdicts.

## Overlap
MTF interprets features; Backtesting evaluates strategy performance.
