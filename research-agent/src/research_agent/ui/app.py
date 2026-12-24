"""Step 7: show the report and the sources next to the answer."""

from __future__ import annotations

import streamlit as st

from research_agent.config import get_settings
from research_agent.agents.pipeline import run_research

st.set_page_config(page_title="Research Agent", page_icon="🔎", layout="wide")

settings = get_settings()

st.title("Research Agent with Web Search")
st.caption(
    f"{settings.llm_provider} · `{settings.groq_model}` · "
    f"up to {settings.max_queries} queries · {settings.max_fact_pages} fact pages"
)

question = st.text_input(
    "Research question",
    value="What is retrieval-augmented generation?",
)
run = st.button("Research", type="primary")

if run:
    if not question.strip():
        st.error("Type a question first.")
    else:
        with st.spinner("Searching, reading pages, and writing the report..."):
            try:
                result = run_research(question)
            except Exception as exc:
                st.error("The research run failed. Please try again.")
                st.caption(str(exc)[:300])
                result = None
        if result:
            st.session_state["result"] = result

result = st.session_state.get("result")
if result:
    left, right = st.columns([2, 1])
    with left:
        st.subheader("Answer")
        st.markdown(result["report"])
        st.subheader("Check")
        if result["check"]["ok"]:
            st.success(result["check"]["summary"])
        else:
            st.warning(result["check"]["summary"])
        if result.get("saved_path"):
            st.caption(f"Saved: {result['saved_path']}")
    with right:
        st.subheader("Sources")
        for index, url in enumerate(result["sources"], start=1):
            page = next((item for item in result["pages"] if item.get("url") == url), {})
            label = page.get("trust_label") or "medium"
            title = page.get("title") or url
            st.markdown(f"**[{index}]** {title}")
            st.caption(f"trust: {label}")
            st.markdown(url)
            facts = [
                item["fact"]
                for item in result["numbered_facts"]
                if item.get("citation") == index
            ]
            for fact in facts:
                st.write(f"- {fact}")
