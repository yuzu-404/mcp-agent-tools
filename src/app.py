import sys
from pathlib import Path

import asyncio
import json
import os

import streamlit as st
from dotenv import load_dotenv
from openai import AsyncOpenAI, OpenAIError
from openai.types.chat import ChatCompletionToolParam

project_root = str(Path(__file__).resolve().parents[1])
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.client.agent_loop import _call_tool, run_agent
from src.client.mcp_client import PROJECT_ROOT, connect_to_server


def show_tools(tools: list[ChatCompletionToolParam]) -> None:
    with st.sidebar.expander("Discovered tool schemas", expanded=True):
        for tool in tools:
            st.json(tool)


def show_tool_call(
    turn: int, name: str, arguments: str, result: str, elapsed_ms: float
) -> None:
    with st.sidebar.expander(f"Turn {turn} · {name} · {elapsed_ms:.0f} ms"):
        st.caption("Model arguments")
        st.code(arguments, language="json")
        st.caption("Tool result")
        st.code(result, language="json")


async def answer_prompt(prompt: str) -> str:
    async with AsyncOpenAI(timeout=20, max_retries=0) as client:
        async with connect_to_server() as session:
            return await run_agent(
                prompt, session, client, on_tools=show_tools, on_tool_call=show_tool_call
            )


load_dotenv(PROJECT_ROOT / ".env")

st.set_page_config(page_title="Enterprise Operations Assistant")
st.title("Enterprise Operations Assistant")
st.sidebar.header("MCP Inspector")
st.sidebar.caption("Submit a prompt to see discovered tools and completed calls.")
async def run_probe(tool_name: str, arguments: dict[str, str]) -> str:
    async with connect_to_server() as session:
        return await _call_tool(
            session, {tool_name}, tool_name, json.dumps(arguments)
        )


with st.sidebar.expander("Security workbench"):
    st.caption("Run sample inputs directly against the MCP tools.")

    probes = {
        "SQL · Multiple statements": (
            "query_database",
            {"sql_query": "SELECT 1; SELECT 2"},
        ),
        "Math · Unsupported function": (
            "calculate_expression",
            {"expression": "sum([1, 2])"},
        ),
    }

    probe_name = st.selectbox("Choose a probe", list(probes))
    tool_name, arguments = probes[probe_name]
    st.json(arguments)

    if st.button("Run probe"):
        with st.spinner("Checking tool response…"):
            result = asyncio.run(run_probe(tool_name, arguments))

        payload = json.loads(result)
        if "error" in payload:
            st.warning(payload["error"])
        else:
            st.write("The tool accepted the input.")

        st.code(result, language="json")
if not os.getenv("OPENAI_API_KEY"):
    st.error("Set OPENAI_API_KEY in your local .env file.")
    st.stop()

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

for role, content in st.session_state.chat_history:
    with st.chat_message(role):
        st.text(content)

if prompt := st.chat_input("Ask about orders, weather, or calculations"):
    st.session_state.chat_history.append(("user", prompt))
    with st.chat_message("user"):
        st.text(prompt)

    with st.chat_message("assistant"), st.spinner("Working on your request…"):
        try:
            answer = asyncio.run(answer_prompt(prompt))
        except OpenAIError:
            answer = "The model request failed. Check your API settings and try again."
        st.text(answer)

    st.session_state.chat_history.append(("assistant", answer))