import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from src.client.agent_loop import run_agent
from src.client.mcp_client import connect_to_server


@pytest.mark.asyncio
async def test_discovers_all_three_tool_schemas():
    async with connect_to_server() as session:
        tools = (await session.list_tools()).tools

    expected = {
        "query_database": "sql_query",
        "get_current_weather": "city",
        "calculate_expression": "expression",
    }
    assert {tool.name for tool in tools} == set(expected)

    for tool in tools:
        parameter = expected[tool.name]
        assert tool.inputSchema["type"] == "object"
        assert parameter in tool.inputSchema["required"]
        assert tool.inputSchema["properties"][parameter]["type"] == "string"


@pytest.mark.asyncio
async def test_agent_chains_sql_and_math_in_three_model_turns():
    turns = 0

    def response(content=None, tool_calls=None):
        message = SimpleNamespace(content=content, tool_calls=tool_calls)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    def tool_call(call_id, name, arguments):
        return SimpleNamespace(
            id=call_id,
            type="function",
            function=SimpleNamespace(name=name, arguments=json.dumps(arguments)),
        )

    async def create(*, messages, tools, **kwargs):
        nonlocal turns
        turns += 1
        assert {tool["function"]["name"] for tool in tools} == {
            "query_database",
            "get_current_weather",
            "calculate_expression",
        }

        if turns == 1:
            return response(tool_calls=[
                tool_call(
                    "sql-1",
                    "query_database",
                    {"sql_query": "SELECT total_cents FROM orders WHERE id = 4492"},
                )
            ])

        message = messages[-1]
        assert message["role"] == "tool"
        payload = json.loads(message["content"])

        if turns == 2:
            assert message["tool_call_id"] == "sql-1"
            total_cents = payload["rows"][0][0]
            assert total_cents == 100000
            return response(tool_calls=[
                tool_call(
                    "math-1",
                    "calculate_expression",
                    {"expression": f"{total_cents} * 35 / 100000"},
                )
            ])

        assert turns == 3
        assert message["tool_call_id"] == "math-1"
        assert payload["result"] == 35
        return response(content="Shipping insurance is $35.00.")

    client = Mock()
    client.chat.completions.create = AsyncMock(side_effect=create)

    async with connect_to_server() as session:
        answer = await run_agent("Calculate insurance for order 4492.", session, client)

    assert turns == 3
    assert answer == "Shipping insurance is $35.00."