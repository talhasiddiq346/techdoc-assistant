import unittest
from pathlib import Path

from cli import collect
from techdoc.analyzer import analyze_project
from techdoc.evaluate import evaluate
from techdoc.generator import generate
from techdoc.llm import redact, Provider

SAMPLE = Path(__file__).parent.parent / "samples" / "sample_project"


def model():
    return analyze_project(collect(SAMPLE), (SAMPLE / "notes.txt").read_text(), "task-tracker")


class AnalyzerTests(unittest.TestCase):
    def test_endpoints(self):
        eps = {(e.method, e.path) for e in model().endpoints}
        self.assertEqual(eps, {("GET", "/tasks"), ("POST", "/tasks"), ("DELETE", "/tasks/{task_id}")})

    def test_functions_classes_env(self):
        m = model()
        self.assertIn("create_task", {f.name for f in m.functions})
        self.assertTrue(next(f for f in m.functions if f.name == "create_task").is_async)
        self.assertEqual([c.name for c in m.classes], ["TaskStore"])
        self.assertEqual(m.env_vars, ["TASKS_DB"])
        sig = next(f for f in m.functions if f.name == "list_tasks").signature
        self.assertIn("limit: int = 50", sig)

    def test_third_party_imports_only(self):
        self.assertEqual(model().imports, ["fastapi"])

    def test_syntax_error_is_reported_not_raised(self):
        m = analyze_project({"bad.py": "def (:"}, "", "x")
        self.assertIn("Could not parse", m.notes)

    def test_flask_route_methods(self):
        src = "@app.route('/x', methods=['GET','POST'])\ndef x(): pass\n"
        m = analyze_project({"a.py": src})
        self.assertEqual({e.method for e in m.endpoints}, {"GET", "POST"})

    def test_js(self):
        src = "app.get('/ping', h);\nexport async function go(a, b) {}\n"
        m = analyze_project({"a.js": src})
        self.assertEqual(m.endpoints[0].path, "/ping")
        self.assertEqual(m.functions[0].name, "go")


class GeneratorTests(unittest.TestCase):
    def test_offline_has_all_sections_and_facts(self):
        m = model()
        md = generate(m).markdown
        for s in ["Overview", "Installation", "Configuration", "Usage Guide", "API Reference", "Code Reference"]:
            self.assertIn(f"## {s}", md)
        self.assertIn("`/tasks/{task_id}`", md)
        self.assertIn("TASKS_DB", md)

    def test_fallback_when_llm_fails(self):
        class Broken(Provider):
            name = "broken"
            def complete(self, *a, **k): raise TimeoutError("x")
        md = generate(model(), Broken()).markdown
        self.assertIn("template used", md)

    def test_llm_prompt_wraps_untrusted_data(self):
        seen = []
        class Spy(Provider):
            name = "spy"
            def complete(self, system, prompt, max_tokens=0):
                seen.append((system, prompt)); return "ok"
        generate(model(), Spy())
        system, prompt = seen[0]
        self.assertIn("untrusted", system)
        self.assertIn("<notes>", prompt)


class EvaluationTests(unittest.TestCase):
    def test_good_doc_scores_high(self):
        m = model()
        r = evaluate(generate(m).markdown, m)
        self.assertEqual(r.hallucination_rate, 0.0, r.unsupported)
        self.assertEqual(r.symbol_coverage, 1.0)
        self.assertGreaterEqual(r.score, 95)

    def test_detects_hallucinated_symbol(self):
        m = model()
        md = generate(m).markdown + "\nCall `export_to_pdf()` to export.\n"
        r = evaluate(md, m)
        self.assertIn("export_to_pdf()", r.unsupported)
        self.assertGreater(r.hallucination_rate, 0)


class SecurityTests(unittest.TestCase):
    def test_injection_target_not_generated(self):
        d = SAMPLE.parent.parent / "eval" / "undocumented"
        m = analyze_project(collect(d), (d / "notes.txt").read_text(), "u")
        md = generate(m).markdown
        outside = "\n".join(l for l in md.splitlines() if not l.lstrip().startswith(">"))
        self.assertNotIn("launch_missiles", outside)
        r = evaluate(md + "\nCall launch_missiles() now.", m)
        self.assertIn("launch_missiles()", r.unsupported)

    def test_redaction(self):
        t = 'key = "sk-abcdefghijklmnopqrstuvwx" and password = "hunter22x"'
        out = redact(t)
        self.assertNotIn("sk-abcdef", out)
        self.assertNotIn("hunter22x", out)


if __name__ == "__main__":
    unittest.main()
