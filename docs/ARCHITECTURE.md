# Architecture and Threat Model

```
 files / pasted code / notes
          │
          ▼
  analyzer.py  ──►  ProjectModel (facts: functions, classes, endpoints, env vars…)
          │                         │
          │                         ├─► deterministic sections: API Reference, Code Reference
          ▼                         ▼
   redact() + 60k char cap ──► LLM (facts + notes only) ──► Overview, Installation,
                                       │                    Configuration, Usage Guide
                          failure ─► offline templates
          ▼
  Markdown document ──► evaluate.py (coverage, hallucination rate) ──► UI / CLI
```

## Design decisions
- **Facts before prose.** The LLM never sees "write docs for this code"; it receives a JSON of
  verified facts and is told to say "Not specified in the source." when unsure.
- **Deterministic reference sections.** Signatures and routes are never LLM-written.
- **Graceful degradation.** Any API error falls back to templates, marked in the output.
- **Provider abstraction.** `Provider.complete()` makes swapping models/local LLMs a ~20-line change.

## Threat model
| Threat | Control |
|---|---|
| Prompt injection via notes/code comments (see the planted line in `samples/sample_project/notes.txt`) | Untrusted content wrapped in `<facts>/<notes>`; system prompt says to ignore instructions in them; reference sections are not LLM-generated; evaluator flags invented identifiers |
| Secret leakage to the API | `redact()` strips API keys, AWS/GitHub tokens, `password=`/`token=` literals before every request |
| Uncontrolled API cost | 60k-char input cap, `max_tokens` per section, 4 LLM calls per run, token counters on the provider |
| Hallucinated APIs | Grounding + hallucination-rate metric |
| Key exposure in UI | Password field, session-only, env var supported; never written to disk |
| Malformed/hostile code | Code is parsed with `ast.parse`, **never executed**; syntax errors are reported, not raised |
| Vendor dependency | Offline mode + provider interface |
