"""Streamlit web UI:  streamlit run app.py"""
import json
import os

import streamlit as st

try:  # local .env support (optional)
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
try:  # Streamlit Cloud: Settings -> Secrets
    for _k in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        if _k in st.secrets and not os.getenv(_k):
            os.environ[_k] = st.secrets[_k]
except Exception:
    pass

from techdoc.analyzer import analyze_project
from techdoc.evaluate import evaluate
from techdoc.generator import generate
from techdoc.llm import get_provider, AnthropicProvider, OpenAIProvider, SessionProvider
import os

# Team members shown in the UI. Fill in the ID (roll number) for each, e.g. "BSCS-2022-001".
TEAM = [
    {"name": "Talha Siddiq", "id": "B04-0923-000038"},
    {"name": "Muhammad Fawwad Ahmed", "id": "B04-0923-000043"},
]


def _team_line() -> str:
    return " · ".join(f"**{m['name']}**" + (f" ({m['id']})" if m["id"] else "") for m in TEAM)


st.set_page_config(page_title="AI Technical Documentation Assistant", page_icon="📝", layout="wide")
st.title("📝 AI-Powered Technical Documentation Assistant")
st.caption("Turn source code and project notes into structured documentation: "
           "API descriptions, installation instructions and usage guides.")
st.markdown("Project by " + _team_line() + " &nbsp;|&nbsp; GenAI / LLM Development, Category I, Project #9")

with st.sidebar:
    st.header("Settings")
    mode = st.radio("Generation mode", ["Offline (templates, no API)", "AI (OpenAI)"] + (["AI (Claude in this session, no key)"] if os.getenv("TECHDOC_DEV") else []) + ["AI (Anthropic API)"])
    key = ""
    if mode == "AI (OpenAI)":
        key = st.text_input("OpenAI API key", type="password", value=os.getenv("OPENAI_API_KEY", ""),
                            help="Or put OPENAI_API_KEY in the .env file. Secrets in your code are redacted before sending.")
    if mode == "AI (Anthropic API)":
        key = st.text_input("Anthropic API key", type="password",
                            value=os.getenv("ANTHROPIC_API_KEY", ""),
                            help="Used only for this session. Secrets in your code are redacted before sending.")
    name = st.text_input("Project name", "my-project", key="pname")
    st.divider()
    st.caption("Team")
    for m in TEAM:
        st.caption(f"• {m['name']}" + (f" — {m['id']}" if m["id"] else ""))

uploads = st.file_uploader("Upload source files (.py, .js, .ts)", accept_multiple_files=True,
                           type=["py", "js", "ts", "jsx", "tsx", "mjs"])
from pathlib import Path

_SAMPLE = Path(__file__).parent / "samples" / "sample_project" / "app.py"


def _load_sample():
    st.session_state["pasted"] = _SAMPLE.read_text(encoding="utf-8") if _SAMPLE.exists() else ""
    st.session_state["notes"] = ("Task Tracker is a small internal service the support team uses "
                                 "to track follow-ups. Runs on port 8000 with uvicorn.")
    st.session_state["pname"] = "task-tracker"


st.button("✨ Load sample project", on_click=_load_sample,
          help="Fills in example code and notes so you can try the tool in one click.")
pasted = st.text_area("…or paste Python code", height=180, key="pasted")
notes = st.text_area("Project notes / informal description (optional)", height=120, key="notes")

if st.button("Generate documentation", type="primary"):
    files = {u.name: u.getvalue().decode("utf-8", "replace") for u in uploads}
    if pasted.strip():
        files["pasted.py"] = pasted
    if not files:
        st.warning("Provide at least one file or paste some code.")
        st.stop()
    model = analyze_project(files, notes, name)
    try:
        if mode == "AI (OpenAI)":
            prov = OpenAIProvider(api_key=key or None)
        elif mode == "AI (Anthropic API)":
            prov = AnthropicProvider(api_key=key)
        elif mode.startswith("AI (Claude"):
            prov = SessionProvider(".queue")
        else:
            prov = get_provider("offline")
    except Exception as e:
        st.error(str(e))
        st.stop()
    with st.spinner("Generating…"):
        res = generate(model, prov)
    rep = evaluate(res.markdown, model)

    tab_doc, tab_raw, tab_eval, tab_facts = st.tabs(["Documentation", "Markdown", "Quality report", "Extracted facts"])
    with tab_doc:
        st.markdown(res.markdown)
    with tab_raw:
        st.code(res.markdown, language="markdown")
        st.download_button("Download .md", res.markdown, file_name=f"{name}-docs.md")
    with tab_eval:
        c = st.columns(4)
        c[0].metric("Overall score", f"{rep.score}/100")
        c[1].metric("Symbol coverage", f"{rep.symbol_coverage:.0%}")
        c[2].metric("Hallucination rate", f"{rep.hallucination_rate:.0%}")
        c[3].metric("Docstring ratio", f"{rep.docstring_ratio:.0%}")
        if rep.unsupported:
            st.warning("Identifiers in the docs that do not exist in the source: " + ", ".join(rep.unsupported))
        st.caption(f"Provider: {res.provider}")
    with tab_facts:
        st.json(model.to_dict())
