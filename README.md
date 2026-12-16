# AI-Powered Technical Documentation Assistant

**Course project — Category I: Enterprise GenAI / IT Application (#9)**
Team: Talha Siddiq, Muhammad Fawwad Ahmed

Converts source code and informal project notes into structured technical
documentation: overview, installation instructions, configuration, usage guide,
API (HTTP endpoint) reference and code reference.

## Why it is more than "paste code into a chatbot"
1. **Static analysis first** (`techdoc/analyzer.py`): Python `ast` extracts functions,
   signatures, classes, FastAPI/Flask routes, env vars and CLI flags; regex fallback for JS/TS.
2. **Grounded generation** (`techdoc/generator.py`): reference sections are rendered
   deterministically from the analysis (cannot hallucinate); narrative sections are written by
   the LLM *only* from the extracted facts.
3. **Automatic evaluation** (`techdoc/evaluate.py`): symbol coverage, endpoint coverage,
   section completeness and a hallucination rate (identifiers in the docs that don't exist in the code).
4. **Works offline**: with no API key a template engine is used, so the app always runs.

## Quick start
```bash
# core + tests need only the standard library
python3 -m unittest discover -s tests -t .

# CLI (offline templates)
python3 cli.py samples/sample_project --notes samples/sample_project/notes.txt --provider offline -o DOCS.md --eval

# AI mode + web UI
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...        # optional; model override: TECHDOC_MODEL
python3 cli.py samples/sample_project --provider anthropic --eval
streamlit run app.py
```

## Layout
| Path | Purpose |
|---|---|
| `techdoc/analyzer.py` | Source → structured `ProjectModel` |
| `techdoc/llm.py` | Providers (Anthropic, offline), secret redaction, input cap |
| `techdoc/generator.py` | Prompts, templates, Markdown assembly, graceful fallback |
| `techdoc/evaluate.py` | Quality metrics |
| `app.py`, `cli.py` | Streamlit UI and command line |
| `tests/` | 13 unit tests |
| `eval/` | 6 test projects, `run_eval.py`, `RESULTS.md` |
| `samples/` | Sample project, notes and generated output |
| `docs/` | `REPORT.md` (final report), architecture + threat model, evaluation plan |

## Disclosure (per course policy)
The system is **API-based + RAG-free grounded generation**: it uses an existing foundation model
(Claude via API). No model was trained or fine-tuned. Our own contribution is the analysis
pipeline, grounding/prompting, evaluation harness, security controls and UI.

## Limitations
Deep analysis is Python-only (JS/TS is best-effort); parameter *descriptions* come from
docstrings, so undocumented code gets thinner docs; dependency names are inferred from imports.

## API key setup
Local: `cp .env.example .env`, paste your key after `OPENAI_API_KEY=` (Anthropic also supported) (the `.env` file is git-ignored).
Streamlit Community Cloud: deploy `app.py`, then App → Settings → Secrets and add
`OPENAI_API_KEY = "your-key"` (see `.streamlit/secrets.toml.example`). Never commit a real key.
