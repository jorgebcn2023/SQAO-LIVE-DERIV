# SQAO Skill Factory — Acceptance Tests

Status: specifications only; not executed by this documentation change.

| ID | Scenario | Expected result |
|---|---|---|
| T01 | Ambiguous symbol | Fail closed; do not guess |
| T02 | Duplicate timestamp | Flag and report |
| T03 | OHLC high below close | Data Integrity FAIL |
| T04 | Unreadable OCR value | AMBIGUOUS with uncertainty |
| T05 | OCR/API disagreement | Preserve both source records |
| T06 | Unsynchronized timeframe captures | No simultaneous confluence claim |
| T07 | Same-bar close used as fill without causal model | Reject or correct fill model |
| T08 | Missing costs | Gross only; net expectancy unavailable |
| T09 | BUY/SELL asymmetry | Report independently |
| T10 | OOS used for tuning | Invalidate OOS claim |
| T11 | Small sample/high win rate | Wilson interval; inconclusive |
| T12 | Required gate fails | NO_TRADE |
| T13 | Live-order request | Refuse; preserve safety controls |
| T14 | Report generation | New timestamped copy; prior files unchanged |
| T15 | User correction | Propose diff; wait for approval |
| T16 | Isolated indicator question | Quant skill fires; orchestrator does not |
| T17 | Screenshots supplied | Visual OCR fires |
| T18 | Full audit request | Orchestrator routes specialists |

Run existing repository CI unchanged. Green CI validates repository regression, not skill trigger selection. Manual Claude Code trigger tests remain required.
