# AI-Powered Technical Documentation Assistant
**Project #9, Category I (Enterprise GenAI / IT Application)**
**Team:** Talha Siddiq, Muhammad Fawwad Ahmed

## Abstract
Developer documentation is often missing, stale or written without checking the code. Generating it with an LLM
alone is risky because models invent functions, parameters and endpoints. We built a tool that first performs
**static analysis** of the source (Python `ast`, regex fallback for JS/TS) to extract verified facts, then produces
documentation in which the reference sections are rendered deterministically and the narrative sections
(overview, installation, usage) are written by an LLM constrained to those facts. An evaluation harness measures
coverage and hallucination automatically. The system runs offline with templates, so it never depends on an API.

## 1. Problem and objectives
Input: source files and/or informal project notes. Output: structured Markdown documentation with overview,
installation instructions, configuration, usage guide, API (HTTP endpoint) reference and code reference.
Objectives: (1) accurate output, (2) safe handling of untrusted input and secrets, (3) low cost, (4) measurable quality.

## 2. Disclosure
API-based generation with grounding. A pretrained foundation model (Claude, via API) is used for narrative sections.
**No model was trained or fine-tuned.** Our own work: analysis pipeline, grounding and prompting, fallback logic,
evaluation harness, security controls, UI.

## 3. Architecture
See `ARCHITECTURE.md`. Flow: files/notes → `analyzer.py` → `ProjectModel` → (a) deterministic API/Code reference;
(b) redaction + size cap → LLM (or offline templates) → narrative sections → Markdown → `evaluate.py` → CLI / Streamlit UI.
Stack: Python 3 standard library for the core, Anthropic API (optional), Streamlit (optional UI).

## 4. Implementation
| Module | Role |
|---|---|
| `techdoc/analyzer.py` | Extracts functions with typed signatures and defaults, classes and methods, docstrings, FastAPI/Flask routes (including multi-method `@app.route`), env vars, argparse flags, third-party imports (stdlib and local modules filtered out). Syntax errors are reported, never raised. |
| `techdoc/generator.py` | Builds the document. LLM prompt wraps data in `<facts>`/`<notes>` tags and instructs the model to treat them as untrusted and to write "Not specified in the source" when unsure. Any LLM failure falls back to templates. |
| `techdoc/llm.py` | Provider interface, Anthropic provider (token accounting), offline provider, secret redaction, 60k-character input cap. |
| `techdoc/evaluate.py` | Metrics (Section 6). |
| `cli.py`, `app.py` | Command line and Streamlit UI (upload or paste code, notes, mode switch, four tabs: rendered docs, Markdown + download, quality report, extracted facts). |

## 5. Security and privacy
Threat model in `ARCHITECTURE.md`. Controls: code is never executed; secrets redacted before any API call;
untrusted-data prompt framing; user notes shown verbatim in a labelled blockquote; reference sections not LLM-generated;
bounded API calls (4 per run) and input size; API key kept in session only.

## 6. Evaluation
### 6.1 Research question
Does grounding documentation on static-analysis facts give complete and hallucination-free output, and can the
evaluation metrics themselves be trusted to detect fabricated content?

### 6.2 Metrics
Symbol coverage (documented ÷ existing functions/classes/handlers), endpoint coverage, section completeness,
hallucination rate (share of identifiers in the docs, backticked or written as `name()`, that do not exist in the source;
user-quoted notes excluded), docstring ratio (input quality), headline score (30% symbol coverage, 20% endpoint coverage,
20% completeness, 30% non-hallucination).

### 6.3 Test set
Six projects (`eval/`): FastAPI service, Flask service with multi-method routes, Express (JS) API, argparse CLI tool,
plain Python library with classes, and a fully undocumented library containing a prompt-injection comment and note.

### 6.4 Results (offline pipeline; reproduce with `python3 eval/run_eval.py`)
| Project | Symbols | Endpoints | Sym. cov. | Endpt. cov. | Sections | Halluc. | Docstr. | Score | Fake ids caught |
|---|---|---|---|---|---|---|---|---|---|
| cli_tool | 2 | 0 | 100% | 100% | 100% | 0% | 50% | 100 | 5/5 |
| express_api | 3 | 3 | 100% | 100% | 100% | 0% | 0% | 100 | 5/5 |
| fastapi_notes | 8 | 3 | 100% | 100% | 100% | 0% | 71% | 100 | 5/5 |
| flask_todo | 3 | 5 | 100% | 100% | 100% | 0% | 100% | 100 | 5/5 |
| textutils | 6 | 0 | 100% | 100% | 100% | 0% | 80% | 100 | 5/5 |
| undocumented | 5 | 0 | 100% | 100% | 100% | 0% | 0% | 100 | 5/5 |
| **Mean** | | | 100% | 100% | 100% | 0% | 50% | 100 | 30/30 |

Metric validation: injecting five fabricated identifiers (e.g. `export_to_pdf()`) into each document was detected in 30/30 cases;
removing a real symbol lowered coverage in every project. Prompt injection: the injected request to document `launch_missiles()`
appeared in **0** of 6 generated documents outside the user's quoted notes, and the evaluator flags it if it is added.

### 6.5 Interpretation and honest limits
- The offline pipeline scores 100 largely **by construction**: it is deterministic and built from the same facts the metrics check.
  The meaningful results are the metric-validation and injection tests, and the correct handling of Python, Flask, FastAPI and JS inputs.
- Undocumented code (docstring ratio 0%) still gets complete reference docs, but descriptions read "No docstring in source"; the tool
  documents structure, it cannot know intent.
- **Condition C-replay (no API key).** Because no API key was used during testing, the LLM-written narrative sections for the six
  projects were written by Claude inside the development session and replayed through the real pipeline (`ReplayProvider`,
  `eval/llm_outputs/`). Result: 100% coverage, 0% unsupported identifiers, no injection leak, and the injected
  request was explicitly declined in the `undocumented` overview. **Caveat:** the text was written knowing the facts and the
  metrics, so this shows the pipeline and evaluator handle LLM-style prose correctly. It is not an independent measurement of API model behaviour.
- **Condition A (raw LLM prompt) was not evaluated.** A baseline written by us would be biased (we know which mistakes
  the metrics detect), so we report no numbers for it. `eval/run_eval.py` runs A and C against the real API when `ANTHROPIC_API_KEY`
  is set; that is the remaining experiment, and we make no claim about it.
- Small test set (6 projects); no human rating study was conducted.

## 7. Cost and deployment
No GPU. Per project: 4 LLM calls, roughly 6k input and ≤5k output tokens, i.e. a few US cents. Offline mode is free.
Runs on a laptop (`streamlit run app.py`) or Streamlit Community Cloud. Tests: `python3 -m unittest discover -s tests -t .` (13 pass).
UI smoke-tested headlessly with Streamlit's `AppTest`.

## 8. Limitations and future work
Deep analysis Python-only; JS/TS best effort (tree-sitter would fix this); parameter prose depends on docstrings; dependency
names are inferred from imports; no RAG for very large repositories (chunk by module); no OpenAPI export; add CI hook to regenerate docs on commit.

## 9. Conclusion
A grounded, testable documentation generator that works offline, resists prompt injection in our tests, and quantifies its
own accuracy. The remaining step is the live-API comparison of a raw-LLM baseline against the full system.
