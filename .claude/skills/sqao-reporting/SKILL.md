---
name: sqao-reporting
description: "Create reproducible SQAO audit deliverables in Excel, PDF, JSON, or dashboard form from validated outputs, preserving provenance, formulas, limitations, and decision controls. Use when an SQAO workbook or report is requested."
---
# SQAO Reporting

## Inputs
Validated specialist outputs, source references, audit timestamp, exact instrument/symbol, requested format.

## Required sections
Executive summary; instrument/source/time/safety; data quality; OCR uncertainty; D1/H4/H1/M15/M5/M1 structure; indicator formulas and parameters; BUY-vs-SELL comparison; cost ledger; Wilson/expectancy/Monte Carlo/drawdown/walk-forward/OOS; risk scenario; verdict; reproducibility manifest and limitations.

## Workbook rules
- Never overwrite master templates or historical audits.
- Create timestamped working copy using Europe/Madrid unless user specifies otherwise.
- Separate raw inputs, OCR estimates, API observations, derived calculations, and inferences.
- Preserve formulas where possible; identify units, sources, timestamps, and parameters.
- Charts identify series, timeframe, units, and source.
- Include validation and error logs.
- Do not create a best-trade table when verdict is NO_TRADE.

## Reconciliation
Reconcile report totals with trade ledger; check formulas, missing cells, chart ranges, labels, and timestamp consistency. State uncompleted calculations and reasons.

## Do not fire
Do not independently invent verdicts or recalculate raw indicators.

## Overlap
Consumes analytical outputs; owns packaging only.
