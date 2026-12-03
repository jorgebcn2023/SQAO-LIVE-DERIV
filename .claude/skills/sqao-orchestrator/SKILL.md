---
name: sqao-orchestrator
description: "Coordinate complete SQAO research audits by routing specialist skills, enforcing data provenance and safety gates, and assembling traceable verdicts. Use for end-to-end SQAO audits and consolidated reports."
---
# SQAO Orchestrator

## Safety
READ_ONLY=true; PAPER_ONLY=true; order_execution=false; execution_eligible=false; default decision=NO_TRADE. Never place, modify, or close real orders. Never request or expose credentials. Require explicit approval for production changes, deployment, or safety-policy changes.

## Workflow
1. Resolve exact instrument and symbol from authoritative evidence; never assume stpRNG.
2. Select OCR_ONLY, API_ONLY, or HYBRID with field-level provenance. Never silently merge sources.
3. Record audit time, timezone, dataset boundaries, and candle closure.
4. Run Data Integrity before indicators, MTF, or backtesting.
5. Invoke Visual OCR only for supplied screenshots or explicit OCR requests.
6. Invoke only relevant specialists: MTF, Quant, Backtesting, Statistical Validation, Risk/Decision, Reporting.
7. Fail closed on ambiguous symbols, corrupt/stale data, unsynchronized snapshots, undocumented required costs, or failed statistical gates.
8. Return lineage, failed checks, uncertainty, limitations, and reproducibility details.

## Output
Instrument/symbol; source mode; timestamp; safety flags; data quality; MTF findings; BUY and SELL results separately; costs; statistical validation; risk scenario; NO_TRADE or non-executable PAPER_ONLY verdict.

## Do not fire
Single indicator explanations, isolated calculations, or code-only debugging.

## Overlap
Coordinates specialists; does not duplicate their calculations.
