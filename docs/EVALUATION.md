# Evaluation Plan and Cost Estimate

## Research question
Does grounding the LLM on static-analysis facts reduce hallucinated identifiers and increase
coverage compared with prompting the same model with raw source only?

## Conditions
| ID | Condition |
|---|---|
| A | Raw-prompt baseline: whole source pasted, "write documentation" (no facts, no deterministic sections) |
| B | Offline templates (this system, no LLM) |
| C | **Full system**: facts + deterministic reference + LLM narrative |

## Test set
8–10 small projects (3 FastAPI, 2 Flask, 2 plain Python libraries, 2 Express). Keep sources and
generated docs in `eval/` for reproducibility. At least two contain undocumented functions and
one contains an injection string in a comment.

## Metrics (automatic, from `techdoc/evaluate.py`)
symbol coverage, endpoint coverage, section completeness, hallucination rate, headline score.

## Metrics (manual, 3 raters, 1–5)
Correctness, clarity, usefulness for a new developer; also "could you install and run it from these instructions alone?" (yes/no).
Report mean ± std per condition and a short error analysis.

## Run
```bash
for p in eval/*/; do
  python3 cli.py "$p" --provider offline   -o out/B_$(basename $p).md --eval
  python3 cli.py "$p" --provider anthropic -o out/C_$(basename $p).md --eval
done
```
Fill the results table (condition × metric) in the final report.

## Current result (sample project, offline mode)
Score 100/100, 0% hallucination, 100% symbol/endpoint coverage, docstring ratio 71% (see `samples/sample_output.md`).
This is a smoke test, not the study above.

## Cost estimate
Per project: 4 narrative calls × ~1.5k input tokens + ≤1.2k output ⇒ ~6k in / ≤5k out tokens ≈
a few US cents (Rs. ~10–30) with a mid-tier model. 100 evaluation runs ≈ Rs. 1,000–3,000.
Hosting: Streamlit Community Cloud or a laptop (free). No GPU needed. Total prototype budget
well inside the Rs. 20k–100k range in the course brief.
