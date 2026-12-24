"""Step 7: a simple chat screen that shows which tool was called."""

from __future__ import annotations

import streamlit as st

from tool_calling_assistant.agents.loop import run_agent
from tool_calling_assistant.config import get_settings

st.set_page_config(page_title="Tool-Calling Assistant", page_icon="🛠️", layout="centered")

settings = get_settings()

st.title("Tool-Calling Assistant")
st.caption(
    f"{settings.llm_provider} · `{settings.active_model}` · "
    f"max {settings.max_steps} steps"
)

if "messages" not in st.session_state:
    st.session_state.messages = []

for item in st.session_state.messages:
    with st.chat_message(item["role"]):
        st.write(item["content"])
        for call in item.get("tool_runs", []):
            status = "ok" if call["ok"] else "error"
            st.info(
                f"Called `{call['tool_name']}` ({status})\n\n"
                f"Arguments: `{call['arguments']}`\n\n"
                f"Result: {call['output']}"
            )

prompt = st.chat_input("Ask about math, weather, or your calendar")
if prompt:
    history = [
        {"role": item["role"], "content": item["content"]}
        for item in st.session_state.messages
    ]
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.write(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            result = run_agent(prompt, history=history)
        st.write(result["answer"])
        if result["tool_runs"]:
            for call in result["tool_runs"]:
                status = "ok" if call["ok"] else "error"
                st.info(
                    f"Called `{call['tool_name']}` ({status})\n\n"
                    f"Arguments: `{call['arguments']}`\n\n"
                    f"Result: {call['output']}"
                )
        else:
            st.caption("No tool was called.")
        st.caption(
            f"Steps: {result['steps']} · Stopped: {result['stopped_reason']} · "
            f"Request: {result.get('request_id', '-')}"
        )

    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": result["answer"],
            "tool_runs": result["tool_runs"],
        }
    )
