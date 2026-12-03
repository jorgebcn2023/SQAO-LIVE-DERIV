---
name: sqao-statistical-validation
description: "Evaluate SQAO backtest reliability using Wilson 95% intervals, expectancy uncertainty, Monte Carlo, drawdown, walk-forward, and untouched out-of-sample robustness. Use after backtests or when statistical validity is requested."
---
# SQAO Statistical Validation

## Preconditions
Require trade-level results, BUY/SELL separation, chronological partitions, and cost assumptions. Net validation requires documented costs.

## Analyses
1. Sample size and win-rate uncertainty; Wilson 95% interval with wins and total trades.
2. Expectancy per trade in R and points/currency where valid; separate gross from net.
3. Profit factor and drawdown with explicit definitions.
4. Monte Carlo resampling with assumptions and dependence limitations.
5. Drawdown distribution and losing-streak analysis.
6. Walk-forward stability and untouched OOS results.
7. Sensitivity to costs, parameters, and OCR uncertainty.
8. Multiple-testing and selection-bias assessment.

## Interpretation
Confidence intervals quantify uncertainty, not guarantees. Small samples remain inconclusive even with high observed win rate. Do not assume correlated trades are independent. Never select solely on raw win rate. A 70% threshold is a research criterion, not proof of durable edge. Missing or contaminated OOS means validation incomplete.

## Output
Metric, estimate, interval/distribution, sample size, assumptions, PASS/WARN/FAIL, interpretation. Default: ROBUSTNESS_NOT_ESTABLISHED unless evidence supports a narrower qualified statement.

## Do not fire
OCR extraction or entry-rule definition.

## Overlap
Backtesting produces the ledger; this skill evaluates statistical reliability.
