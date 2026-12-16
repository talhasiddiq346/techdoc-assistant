"""Static analysis: turn source code into a structured, factual model.

The LLM is only allowed to describe what is found here, which is the main
defence against hallucinated functions/endpoints (see docs/ARCHITECTURE.md).
"""
from __future__ import annotations

import ast
import re
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path

ROUTE_METHODS = {"get", "post", "put", "delete", "patch", "route"}


@dataclass
class Param:
    name: str
    annotation: str = ""
    default: str = ""


@dataclass
class Function:
    name: str
    params: list[Param] = field(default_factory=list)
    returns: str = ""
    doc: str = ""
    is_async: bool = False
    lineno: int = 0
    file: str = ""
    owner: str = ""  # class name for methods

    @property
    def signature(self) -> str:
        ps = []
        for p in self.params:
            s = p.name
            if p.annotation:
                s += f": {p.annotation}"
            if p.default:
                s += f" = {p.default}"
            ps.append(s)
        ret = f" -> {self.returns}" if self.returns else ""
        return f"{'async ' if self.is_async else ''}def {self.name}({', '.join(ps)}){ret}"


@dataclass
class Class:
    name: str
    bases: list[str] = field(default_factory=list)
    doc: str = ""
    methods: list[Function] = field(default_factory=list)
    lineno: int = 0
    file: str = ""


@dataclass
class Endpoint:
    method: str
    path: str
    handler: str
    doc: str = ""
    file: str = ""
    lineno: int = 0


@dataclass
class ProjectModel:
    name: str = "project"
    files: list[str] = field(default_factory=list)
    functions: list[Function] = field(default_factory=list)
    classes: list[Class] = field(default_factory=list)
    endpoints: list[Endpoint] = field(default_factory=list)
    imports: list[str] = field(default_factory=list)
    env_vars: list[str] = field(default_factory=list)
    cli_args: list[str] = field(default_factory=list)
    notes: str = ""
    languages: list[str] = field(default_factory=list)

    def symbols(self) -> set[str]:
        """Every identifier that legitimately exists in the code."""
        s = {f.name for f in self.functions}
        for c in self.classes:
            s.add(c.name)
            s.update(m.name for m in c.methods)
        s.update(e.handler for e in self.endpoints)
        return s

    def to_dict(self) -> dict:
        return asdict(self)


def _unparse(node) -> str:
    try:
        return ast.unparse(node) if node is not None else ""
    except Exception:
        return ""


def _func(node, file: str, owner: str = "") -> Function:
    a = node.args
    params: list[Param] = []
    pos = a.posonlyargs + a.args
    defaults = [None] * (len(pos) - len(a.defaults)) + list(a.defaults)
    for arg, d in zip(pos, defaults):
        if arg.arg in ("self", "cls"):
            continue
        params.append(Param(arg.arg, _unparse(arg.annotation), _unparse(d)))
    if a.vararg:
        params.append(Param("*" + a.vararg.arg, _unparse(a.vararg.annotation)))
    for arg, d in zip(a.kwonlyargs, a.kw_defaults):
        params.append(Param(arg.arg, _unparse(arg.annotation), _unparse(d)))
    if a.kwarg:
        params.append(Param("**" + a.kwarg.arg, _unparse(a.kwarg.annotation)))
    return Function(node.name, params, _unparse(node.returns),
                    (ast.get_docstring(node) or "").strip(),
                    isinstance(node, ast.AsyncFunctionDef), node.lineno, file, owner)


def _route_from_decorator(dec, node, file: str):
    """Detect @app.get('/x') (FastAPI) and @app.route('/x', methods=[...]) (Flask)."""
    if not (isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute)):
        return []
    verb = dec.func.attr.lower()
    if verb not in ROUTE_METHODS or not dec.args:
        return []
    first = dec.args[0]
    if not (isinstance(first, ast.Constant) and isinstance(first.value, str)):
        return []
    methods = [verb.upper()]
    if verb == "route":
        methods = ["GET"]
        for kw in dec.keywords:
            if kw.arg == "methods" and isinstance(kw.value, (ast.List, ast.Tuple)):
                methods = [e.value.upper() for e in kw.value.elts
                           if isinstance(e, ast.Constant)]
    doc = (ast.get_docstring(node) or "").strip()
    return [Endpoint(m, first.value, node.name, doc, file, node.lineno) for m in methods]


def analyze_python(source: str, file: str, model: ProjectModel) -> None:
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        model.notes += f"\n[warning] Could not parse {file}: {e.msg} (line {e.lineno})"
        return
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            model.imports += [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            model.imports.append(node.module.split(".")[0])
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            model.functions.append(_func(node, file))
            for dec in node.decorator_list:
                model.endpoints += _route_from_decorator(dec, node, file)
        elif isinstance(node, ast.ClassDef):
            c = Class(node.name, [_unparse(b) for b in node.bases],
                      (ast.get_docstring(node) or "").strip(), [], node.lineno, file)
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    c.methods.append(_func(item, file, node.name))
            model.classes.append(c)
    # environment variables and argparse flags
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = _unparse(node.func)
            if fn in ("os.getenv", "os.environ.get", "getenv") and node.args \
                    and isinstance(node.args[0], ast.Constant):
                model.env_vars.append(str(node.args[0].value))
            if fn.endswith("add_argument") and node.args \
                    and isinstance(node.args[0], ast.Constant):
                model.cli_args.append(str(node.args[0].value))
        elif isinstance(node, ast.Subscript) and _unparse(node.value) == "os.environ":
            if isinstance(node.slice, ast.Constant):
                model.env_vars.append(str(node.slice.value))


_JS_FUNC = re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)", re.M)
_JS_ARROW = re.compile(r"^\s*(?:export\s+)?const\s+(\w+)\s*=\s*(?:async\s*)?\(([^)]*)\)\s*=>", re.M)
_JS_ROUTE = re.compile(r"\b(?:app|router)\.(get|post|put|delete|patch)\(\s*['\"]([^'\"]+)['\"]")


def analyze_generic(source: str, file: str, model: ProjectModel) -> None:
    """Best-effort regex pass for JS/TS so non-Python projects still work."""
    for rx in (_JS_FUNC, _JS_ARROW):
        for m in rx.finditer(source):
            params = [Param(p.strip().split("=")[0].strip())
                      for p in m.group(2).split(",") if p.strip()]
            line = source.count("\n", 0, m.start()) + 1
            model.functions.append(Function(m.group(1), params, lineno=line, file=file))
    for m in _JS_ROUTE.finditer(source):
        line = source.count("\n", 0, m.start()) + 1
        model.endpoints.append(Endpoint(m.group(1).upper(), m.group(2), "(handler)", "", file, line))
    model.env_vars += re.findall(r"process\.env\.(\w+)", source)


def analyze_project(files: dict[str, str], notes: str = "", name: str = "project") -> ProjectModel:
    """files maps filename -> source text. notes is free-form project notes."""
    model = ProjectModel(name=name, notes=notes.strip())
    langs = set()
    for fname, src in files.items():
        model.files.append(fname)
        ext = Path(fname).suffix.lower()
        if ext == ".py":
            langs.add("Python")
            analyze_python(src, fname, model)
        elif ext in (".js", ".ts", ".jsx", ".tsx", ".mjs"):
            langs.add("JavaScript/TypeScript")
            analyze_generic(src, fname, model)
    model.languages = sorted(langs)
    local = {Path(f).stem for f in model.files}
    model.imports = sorted({i for i in model.imports
                            if i not in sys.stdlib_module_names and i not in local})
    model.env_vars = sorted(set(model.env_vars))
    model.cli_args = sorted(set(model.cli_args))
    return model
