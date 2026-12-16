"""LLM providers. The app works without any API key via OfflineProvider."""
from __future__ import annotations

import os
import re

# Redact obvious secrets before any text leaves the machine.
_SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"ghp_[A-Za-z0-9]{30,}"),
    re.compile(r"(?i)(api[_-]?key|secret|token|password)\s*[=:]\s*['\"][^'\"]{6,}['\"]"),
]
MAX_INPUT_CHARS = 60_000  # cost / context control


def redact(text: str) -> str:
    for rx in _SECRET_PATTERNS:
        text = rx.sub("[REDACTED]", text)
    return text


class Provider:
    name = "base"

    def complete(self, system: str, prompt: str, max_tokens: int = 1200) -> str:
        raise NotImplementedError


class OfflineProvider(Provider):
    """No LLM: signals the generator to use deterministic templates."""
    name = "offline"

    def complete(self, system: str, prompt: str, max_tokens: int = 1200) -> str:
        raise RuntimeError("OfflineProvider cannot complete prompts")


class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self, model: str | None = None, api_key: str | None = None):
        try:
            import anthropic
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("Install the SDK: pip install anthropic") from e
        key = api_key or os.getenv("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set")
        self.client = anthropic.Anthropic(api_key=key)
        self.model = model or os.getenv("TECHDOC_MODEL", "claude-sonnet-5-5")
        self.input_tokens = 0
        self.output_tokens = 0

    def complete(self, system: str, prompt: str, max_tokens: int = 1200) -> str:
        r = self.client.messages.create(
            model=self.model, max_tokens=max_tokens, system=system,
            messages=[{"role": "user", "content": redact(prompt)[:MAX_INPUT_CHARS]}],
        )
        self.input_tokens += r.usage.input_tokens
        self.output_tokens += r.usage.output_tokens
        return "".join(b.text for b in r.content if b.type == "text").strip()


class OpenAIProvider(Provider):
    """OpenAI Chat Completions via plain HTTPS (no extra package needed)."""
    name = "openai"

    def __init__(self, model: str | None = None, api_key: str | None = None):
        self.key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.key:
            raise RuntimeError("OPENAI_API_KEY is not set")
        self.model = model or os.getenv("TECHDOC_OPENAI_MODEL", "gpt-4o-mini")
        self.input_tokens = 0
        self.output_tokens = 0

    def complete(self, system: str, prompt: str, max_tokens: int = 1200) -> str:
        import json, urllib.request, urllib.error
        body = json.dumps({
            "model": self.model, "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": redact(prompt)[:MAX_INPUT_CHARS]}],
        }).encode()
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions", data=body,
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.load(r)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"OpenAI error {e.code}: {e.read().decode()[:200]}") from None
        u = d.get("usage", {})
        self.input_tokens += u.get("prompt_tokens", 0)
        self.output_tokens += u.get("completion_tokens", 0)
        return d["choices"][0]["message"]["content"].strip()


class ReplayProvider(Provider):
    """Serves pre-written section text from <dir>/<project>/<Section>.md.

    Used for API-free testing: the text was written by Claude inside the
    coding session (not via the API) and replayed through the real pipeline.
    """
    name = "replay"

    def __init__(self, directory):
        from pathlib import Path
        self.dir = Path(directory)

    def complete(self, system: str, prompt: str, max_tokens: int = 1200) -> str:
        sec = re.search(r"Write the '([^']+)' section", prompt).group(1)
        proj = re.search(r'"name":\s*"([^"]+)"', prompt).group(1)
        f = self.dir / proj / (sec.replace(" ", "_") + ".md")
        if not f.exists():
            raise FileNotFoundError(f)
        return f.read_text(encoding="utf-8").strip()


class SessionProvider(Provider):
    """Human/assistant-in-the-loop provider for API-free testing.

    Writes each request to <dir>/requests/<id>.json and waits for the answer in
    <dir>/responses/<id>.md (written by Claude inside the coding session).
    """
    name = "claude-session"

    def __init__(self, directory=".queue", timeout: int = 300):
        from pathlib import Path
        self.req = Path(directory) / "requests"
        self.res = Path(directory) / "responses"
        self.req.mkdir(parents=True, exist_ok=True)
        self.res.mkdir(parents=True, exist_ok=True)
        self.timeout = timeout

    def complete(self, system: str, prompt: str, max_tokens: int = 1200) -> str:
        import json, time, uuid
        rid = f"{int(time.time()*1000)}-{uuid.uuid4().hex[:6]}"
        (self.req / f"{rid}.json").write_text(json.dumps(
            {"id": rid, "system": system, "prompt": redact(prompt)[:MAX_INPUT_CHARS]}, indent=2))
        out = self.res / f"{rid}.md"
        end = time.time() + self.timeout
        while time.time() < end:
            if out.exists():
                time.sleep(0.2)
                return out.read_text(encoding="utf-8").strip()
            time.sleep(0.5)
        raise TimeoutError("no answer from the session within %ss" % self.timeout)


def get_provider(kind: str = "auto") -> Provider:
    if kind == "offline":
        return OfflineProvider()
    if kind in ("openai", "auto") and os.getenv("OPENAI_API_KEY"):
        return OpenAIProvider()
    if kind in ("anthropic", "auto") and os.getenv("ANTHROPIC_API_KEY"):
        return AnthropicProvider()
    if kind == "openai":
        raise RuntimeError("OPENAI_API_KEY is not set")
    if kind == "anthropic":
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
    return OfflineProvider()
