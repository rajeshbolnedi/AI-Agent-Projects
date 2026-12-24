"""Step 7: show the answer, chart, summary, and the code that ran."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from data_analyst_agent.agents.analyze import analyze_question
from data_analyst_agent.config import PROJECT_ROOT, get_settings
from data_analyst_agent.data.load import DataLoadError, source_kind
from data_analyst_agent.data.profile import format_profile, profile_source

SAMPLE_CSV = PROJECT_ROOT / "data" / "sample_sales.csv"
SAMPLE_SQLITE = PROJECT_ROOT / "data" / "sample_sales.sqlite"
UPLOAD_DIR = PROJECT_ROOT / "output" / "uploads"

st.set_page_config(page_title="Data Analyst Agent", page_icon="📊", layout="wide")

settings = get_settings()

st.title("Data Analyst Agent")
st.caption(
    f"{settings.llm_provider} · `{settings.groq_model}` · "
    f"max {settings.max_retries} retries · {settings.code_timeout_seconds}s code limit"
)

source_choice = st.radio(
    "Data source",
    ["Sample CSV", "Sample SQLite", "Upload a file"],
    horizontal=True,
)

uploaded_path: Path | None = None
if source_choice == "Sample CSV":
    data_path = SAMPLE_CSV
elif source_choice == "Sample SQLite":
    data_path = SAMPLE_SQLITE
else:
    uploaded = st.file_uploader("CSV or SQLite file", type=["csv", "sqlite", "sqlite3", "db"])
    data_path = None
    if uploaded is not None:
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        uploaded_path = UPLOAD_DIR / uploaded.name
        uploaded_path.write_bytes(uploaded.getvalue())
        data_path = uploaded_path

question = st.text_input(
    "Business question",
    value="What is total revenue by region?",
)
run = st.button("Analyze", type="primary")

if data_path is not None:
    try:
        profile = profile_source(data_path)
        with st.expander("Data profile", expanded=False):
            st.text(format_profile(profile))
    except DataLoadError as exc:
        st.error(str(exc))
        data_path = None

if run:
    if data_path is None:
        st.error("Choose or upload a CSV or SQLite file first.")
    elif not question.strip():
        st.error("Type a question first.")
    else:
        with st.spinner("Writing code, running it, and summarizing the result..."):
            try:
                source_kind(data_path)
                result = analyze_question(
                    data_path,
                    question.strip(),
                    chart_name=data_path.name.replace(".", "-"),
                )
            except Exception:
                st.error("The analysis failed. Please try again.")
                result = None
        if result:
            st.session_state["result"] = result

result = st.session_state.get("result")
if result:
    left, right = st.columns([3, 2])
    with left:
        st.subheader("Summary")
        for line in result["summary"]:
            st.write(line)
        st.subheader("Chart")
        st.plotly_chart(result["figure"], use_container_width=True)
        st.subheader("Result table")
        st.dataframe(pd.DataFrame(result["result"]["rows"]), use_container_width=True)
    with right:
        st.subheader("Code that ran")
        st.caption(
            f"{result['ran_language']} · retries used: {result['retries_used']}"
        )
        st.code(result["ran_code"], language=result["ran_language"])
        st.caption("This is the snippet that produced the table, chart, and summary.")
        with st.expander("All attempts", expanded=result["retries_used"] > 0):
            for attempt in result["attempts"]:
                st.markdown(f"**Attempt {attempt['attempt']}** · `{attempt['language']}`")
                st.code(attempt["code"] or "", language=attempt["language"] or "text")
                if attempt["error"]:
                    st.error(attempt["error"])
                else:
                    st.success("This attempt succeeded.")
