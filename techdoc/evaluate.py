"""Quantitative evaluation of generated documentation against the source facts."""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict

from .analyzer import ProjectModel

REQUIRED = ["Overview", "Installation", "Usage Guide", "API Reference", "Code Reference"]
_TICK = re.compile(r"`([^`\n]+)`")
_CALL = re.compile(r"\b([A-Za-z_]\w*)\(\)")
_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\(\))?$")
# generic words/commands legitimately appearing in docs
_COMMON = {"python", "pip", "bash", "npm", "install", "venv", "curl", "node", "get", "post",
           "put", "delete", "patch", "result", "true", "false", "none", "git", "source",
           "localhost", "main", "app", "run", "streamlit", "uvicorn", "flask", "fastapi"}


@dataclass
class Report:
    symbol_coverage: float
    endpoint_coverage: float
    section_completeness: float
    hallucination_rate: float
    unsupported: list[str]
    docstring_ratio: float

    def to_dict(self):
        return asdict(self)

    @property
    def score(self) -> float:
        """Single 0-100 headline number."""
        return round(100 * (0.3 * self.symbol_coverage + 0.2 * self.endpoint_coverage
                            + 0.2 * self.section_completeness + 0.3 * (1 - self.hallucination_rate)), 1)


def _allowed(m: ProjectModel) -> set[str]:
    a = {s.lower() for s in m.symbols()} | {x.lower() for x in _COMMON}
    for f in m.functions + [x for c in m.classes for x in c.methods]:
        a.update(p.name.lstrip("*").lower() for p in f.params)
        a.update(re.findall(r"[A-Za-z_]\w*", f.signature.lower()))
    a.update(i.lower() for i in m.imports)
    a.update(v.lower() for v in m.env_vars)
    a.update(x.lower().strip("-") for x in m.cli_args)
    for f in m.files:
        a.add(f.lower())
    for e in m.endpoints:
        a.add(e.path.lower())
    for c in m.classes:
        a.update(b.lower() for b in c.bases)
    for f in m.functions:  # annotation / default tokens
        for p in f.params:
            a.update(re.findall(r"[A-Za-z_]\w*", (p.annotation + " " + p.default).lower()))
    return a


def evaluate(doc_md: str, m: ProjectModel) -> Report:
    low = doc_md.lower()
    syms = m.symbols()
    cov = sum(1 for s in syms if s.lower() in low) / len(syms) if syms else 1.0
    ep = (sum(1 for e in m.endpoints if e.path.lower() in low) / len(m.endpoints)) if m.endpoints else 1.0
    sec = sum(1 for s in REQUIRED if f"## {s}".lower() in low) / len(REQUIRED)

    allowed = _allowed(m)
    # user-quoted notes (blockquotes) are not generated content
    body = "\n".join(l for l in doc_md.splitlines() if not l.lstrip().startswith(">"))
    ticked = [t.strip() for t in _TICK.findall(body)]
    ticked += [c + "()" for c in _CALL.findall(re.sub(r"`[^`\n]*`", "", body))]
    unsupported = []
    checked = 0
    for t in ticked:
        if _IDENT.match(t):
            checked += 1
            if t.rstrip("()").lower() not in allowed:
                unsupported.append(t)
    hall = len(set(unsupported)) / len(set(t for t in ticked if _IDENT.match(t))) if checked else 0.0

    documented = [f for f in m.functions] + [x for c in m.classes for x in c.methods]
    doc_ratio = (sum(1 for f in documented if f.doc) / len(documented)) if documented else 1.0
    return Report(round(cov, 3), round(ep, 3), round(sec, 3), round(hall, 3),
                  sorted(set(unsupported)), round(doc_ratio, 3))
