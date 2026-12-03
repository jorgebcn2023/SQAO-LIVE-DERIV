---
name: sqao-risk-decision
description: "Apply SQAO fail-closed research risk controls to a candidate setup, assessing entry reference, invalidation, stop, targets, risk/reward, and PAPER_ONLY eligibility. Use for candidate evaluation or final SQAO decisions."
---
# SQAO Risk and Decision Engine

## Hard controls
READ_ONLY=true; PAPER_ONLY=true; order_execution=false; execution_eligible=false. No broker calls or live order placement/modification/closure. Missing required inputs means NO_TRADE.

## Required inputs
Validated symbol; reference price and timestamp; MTF context; entry trigger and invalidation; ATR/volatility; verified contract/pip value and account risk parameters if sizing is requested; documented costs for net R:R.

## Procedure
1. Confirm upstream data and statistical gates.
2. Direction is BUY, SELL, or NONE; never force a direction.
3. Entry is a condition/reference, not a guaranteed fill.
4. Stop is at structural/volatility invalidation and on the correct side.
5. Calculate gross R:R; calculate net R:R only with documented costs.
6. Size only with verified contract specs, pip value, equity, and risk budget; otherwise omit.
7. Apply configured loss/drawdown/exposure limits only when values are available.
8. Failed gates, MTF conflict, weak statistical evidence, or uncertain OCR levels => NO_TRADE.
9. Passing scenarios remain PAPER_ONLY, never live execution instructions.

## Output
decision, mode, data_mode, order_execution, execution_eligible, direction, entry_reference, stop_loss, take_profit_levels, risk_points, reward_points, gross_rr, net_rr, risk_checks, reasons, source_refs, timestamp.

## Do not fire
Confidence intervals or report generation.

## Overlap
Statistical Validation assesses evidence; this skill applies risk gates.
