# SQAO Skill Factory V3.3

Nine Claude Code Agent Skills for SQAO research. This instruction layer does not replace the engine, API, or workflows.

## Safety
READ_ONLY=true; PAPER_ONLY=true; order_execution=false; execution_eligible=false; default decision=NO_TRADE. No secrets or broker credentials. No live order actions. Explicit approval required for production changes or safety-policy changes.

## Skills
sqao-orchestrator; sqao-data-integrity; sqao-visual-ocr; sqao-mtf-analysis; sqao-quant-engine; sqao-backtesting; sqao-statistical-validation; sqao-risk-decision; sqao-reporting.

## Routing
Orchestrator -> Data Integrity -> Visual OCR when screenshots exist -> MTF/Quant -> Backtesting -> Statistical Validation -> Risk/Decision -> Reporting. Invoke only what the task requires.

## Source modes
OCR_ONLY: visual evidence and labelled estimates. API_ONLY: validated API data. HYBRID: field-level provenance required; never silently merge or overwrite sources.

## Compatibility audit of repository main
- Default branch inspected: main.
- README labels API/documentation V2.6.0 and describes V2.1/V2.5/V3.2.0 features.
- Existing CI test workflow invokes ENGINE.test_sqao_v35_engine, ENGINE.test_sqao_v35_advanced, and ENGINE.test_sqao_v35_pipeline, indicating code/test evolution beyond the README version labels.
- Existing visual extraction module is ENGINE/chart_visual_extraction.py (module VERSION 2.5.0); quantitative Step Index utilities include ENGINE/step_index_quant.py and ENGINE/step_index_research.py.
- No existing SKILL.md files were returned by repository code search.
- This PR adds guidance only; it does not change ENGINE, API, CONNECTOR, GPT, production configuration, or existing workflows.
- README/CI version-label mismatch remains unresolved and is not changed here.

## Test status
Acceptance scenarios are specifications, not passed results. CI must run on this branch for repository regression. Skill auto-triggering requires separate manual Claude Code tests.

## Use
Open repository root in Claude Code. Skills are stored under .claude/skills/<skill-name>/SKILL.md. Verify discovery before relying on automatic invocation.
