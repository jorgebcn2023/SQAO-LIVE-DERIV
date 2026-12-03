# Work Audit and Skill Prioritization

Estimates are hypotheses, not measured savings. Validate with a two-week usage log.

| Skill | Repeated work replaced | Cadence | Estimated hours saved/week | Failure risk |
|---|---|---:|---:|---|
| Orchestrator | Re-explaining audit sequence and safety | Per audit | 0.5–1.5 | Wrong delegation |
| Data Integrity | Manual OHLC/timestamp checks | Per dataset | 0.5–1.0 | Bad source metadata |
| Visual OCR | Screenshot transcription | When screenshots arrive | 0.5–2.0 | False precision |
| MTF Analysis | Repeated timeframe review | Per market review | 0.5–1.0 | Unsynchronized snapshots |
| Quant Engine | Repeated indicator calculations | Per dataset | 0.5–1.0 | Formula mismatch |
| Backtesting | Rebuilding causal BUY/SELL tests | Per strategy iteration | 1.0–3.0 | Lookahead/cost omissions |
| Statistical Validation | Repeated robustness checks | Per backtest | 0.5–1.5 | Overstated significance |
| Risk/Decision | Reapplying risk gates | Per candidate | 0.25–0.75 | Missing contract inputs |
| Reporting | Reformatting tables/charts/logs | Per report | 1.0–2.0 | Reconciliation errors |

Priority: Data Integrity; Visual OCR; Backtesting; Statistical Validation; Risk/Decision; MTF Analysis; Quant Engine; Reporting; Orchestrator refinement. Savings are not guaranteed and must be measured.
