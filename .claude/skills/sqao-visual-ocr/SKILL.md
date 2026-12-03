---
name: sqao-visual-ocr
description: "Extract visible chart information from supplied SQAO screenshots using OCR and pixel geometry while preserving raw evidence, confidence, uncertainty, and ambiguity. Use when chart images are supplied or visual OCR is requested."
---
# SQAO Visual OCR

## Procedure
1. Inventory images; assign stable IDs. Record symbol, timeframe, platform, and capture time only when legible.
2. Preserve originals unchanged.
3. Extract only visible text, numeric labels, indicator readouts, annotations, and candle geometry.
4. For geometry estimates, document plot bounds, axis calibration, time mapping, candle spacing, and pixel-to-price conversion.
5. Store each field with value, unit, image ID, method, confidence, uncertainty, and status: VISUAL_RAW, OCR_ESTIMATE, AMBIGUOUS, or NOT_VISIBLE.
6. Do not silently resolve unreadable digits or claim exact OHLC without defensible calibration and time mapping.
7. Never invent candles, indicator settings, spread, commission, or slippage.
8. Keep OCR estimates separate from API OHLC; HYBRID requires field-level source tags.

## Backtesting
Screenshot-reconstructed series are approximate. Label tests PROVISIONAL_OCR_BACKTEST and quantify extraction uncertainty. Never present them as API-grade OHLC evidence.

## Output
Image inventory; extracted fields; calibration; confidence/uncertainty; ambiguity log; invisible fields; suitability for indicators/backtesting.

## Do not fire
Structured OHLC/API-only tasks with no image processing.

## Overlap
Data Integrity validates the extracted dataset; this skill performs extraction only.
