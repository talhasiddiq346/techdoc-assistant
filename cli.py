"""Command-line interface.

  python cli.py samples/sample_project -o DOCS.md
  python cli.py mycode.py --notes notes.txt --provider anthropic
"""
import argparse
import json
import sys
from pathlib import Path

from techdoc.analyzer import analyze_project
from techdoc.evaluate import evaluate
from techdoc.generator import generate
from techdoc.llm import get_provider

EXTS = {".py", ".js", ".ts", ".jsx", ".tsx", ".mjs"}
SKIP = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}


def collect(path: Path) -> dict[str, str]:
    if path.is_file():
        return {path.name: path.read_text(encoding="utf-8", errors="replace")}
    out = {}
    for p in sorted(path.rglob("*")):
        if p.is_file() and p.suffix in EXTS and not (set(p.parts) & SKIP):
            out[str(p.relative_to(path))] = p.read_text(encoding="utf-8", errors="replace")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="AI-Powered Technical Documentation Assistant")
    ap.add_argument("path", help="source file or project folder")
    ap.add_argument("--notes", help="text file with project notes")
    ap.add_argument("--name", help="project name (default: folder name)")
    ap.add_argument("--provider", choices=["auto", "offline", "anthropic"], default="auto")
    ap.add_argument("-o", "--output", help="write Markdown here (default: stdout)")
    ap.add_argument("--eval", action="store_true", help="print evaluation report to stderr")
    a = ap.parse_args(argv)

    p = Path(a.path)
    files = collect(p)
    if not files:
        print("No supported source files found.", file=sys.stderr)
        return 1
    notes = Path(a.notes).read_text(encoding="utf-8") if a.notes else ""
    model = analyze_project(files, notes, a.name or p.stem if p.is_file() else (a.name or p.name))
    prov = get_provider(a.provider)
    res = generate(model, prov)
    if a.output:
        Path(a.output).write_text(res.markdown, encoding="utf-8")
        print(f"Wrote {a.output} (provider: {res.provider})", file=sys.stderr)
    else:
        print(res.markdown)
    if a.eval:
        r = evaluate(res.markdown, model)
        print(json.dumps({**r.to_dict(), "score": r.score}, indent=2), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
