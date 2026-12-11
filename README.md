# MCP Agent Tools

A Streamlit assistant for enterprise operations. It uses `gpt-4o-mini` to look up orders in a seeded SQLite database, fetch current weather from Open-Meteo, and calculate arithmetic with a restricted Python AST evaluator.

[Live Streamlit app](https://mcp-agent-toolsx.streamlit.app/)

## Architecture

The Streamlit UI sends the prompt to the agent loop. The loop discovers tools from the FastMCP server over `stdio` and passes their schemas to OpenAI. When the model requests a tool, the client runs it through MCP and sends the result back to the model with the matching `tool_call_id`. The loop allows up to five model turns.

```mermaid
sequenceDiagram
    participant User
    participant UI as Streamlit
    participant Agent as Agent loop and MCP client
    participant LLM as OpenAI model
    participant MCP as FastMCP server
    User->>UI: Enter prompt
    UI->>Agent: Start agent run
    Agent->>MCP: Discover tools over stdio
    MCP-->>Agent: Tool descriptions and schemas
    Agent->>LLM: Send prompt and tool schemas
    loop For each requested tool call
        LLM-->>Agent: Tool name, arguments, and call ID
        Agent->>MCP: Dispatch tool call over stdio
        MCP->>MCP: Validate input and execute tool
        MCP-->>Agent: Tool result
        Agent-->>UI: Show arguments, result, and elapsed time
        Agent->>LLM: Send tool result with matching call ID
    end
    LLM-->>Agent: Final answer
    Agent-->>UI: Display answer
    UI-->>User: Show answer and tool timeline
```

| Path | Role |
| --- | --- |
| `src/app.py` | Streamlit chat, MCP inspector, and security workbench |
| `src/client/agent_loop.py` | Model calls, schema translation, and tool orchestration |
| `src/client/mcp_client.py` | MCP subprocess and `stdio` session |
| `src/server/mcp_server.py` | FastMCP server and tool registration |
| `src/server/tools/` | SQLite, weather, and math implementations |
| `data/enterprise_ops.db` | SQLite database with 26 seeded records |
| `tests/` | Tool, client, and security tests |

## Run locally

Prerequisites are [uv](https://docs.astral.sh/uv/), Python 3.11, and an OpenAI API key for the chat and CLI agent. The test suite runs without an API key.

```bash
git clone https://github.com/yuzu-404/mcp-agent-tools.git
cd mcp-agent-tools
uv sync --locked
cp .env.example .env
```

Set `OPENAI_API_KEY` in your local `.env` file. The hosted app reads the key from Streamlit Community Cloud secrets.

```bash
# Launch the Streamlit UI
uv run python -m streamlit run src/app.py

# Start the MCP server directly over stdio
uv run python -m src.server.mcp_server

# Run the automated suite
uv run pytest -v
```

The standalone server waits for a client to communicate over standard input and output. The Streamlit app starts that subprocess automatically.

## Tools and security boundaries

| Tool | Behavior and limits |
| --- | --- |
| `query_database` | Accepts a single `SELECT`, opens SQLite with `mode=ro`, and uses SQLite's authorizer to restrict table reads and functions. It returns up to 100 rows and sets a query deadline. |
| `get_current_weather` | Geocodes a city through Open-Meteo and returns temperature, conditions, precipitation, and wind speed. It uses fixed endpoints, request timeouts, and structured errors for rate limits and failures. |
| `calculate_expression` | Parses expressions with `ast.parse` and visits only supported numeric constants, operators, and named math functions. It limits expression length, exponent size, and numeric magnitude. It does not execute expressions with Python's `eval()` or `exec()`. |

The SQL tool uses SQLite's authorizer alongside the statement check and read-only connection. The Python AST visitor is used by the math tool.

## Security verification

The sidebar workbench sends predefined inputs directly to the MCP tools. The test suite also verifies that valid queries and calculations still work after rejected requests.

| Input tested | Observed result |
| --- | --- |
| `SELECT 1; SELECT 2` | Rejected with “Provide one SELECT statement.” |
| `SELECT name FROM sqlite_schema` | Rejected by the SQLite authorizer |
| `sum([1, 2])` | Rejected with “Invalid or unsupported math expression.” |
| `(1).real` | Rejected because attribute access is outside the math allowlist |

The full local suite passed **15 tests**, covering tool behavior, MCP discovery, a chained SQL-to-math workflow, and security rejections. Weather HTTP responses and model responses are mocked in the automated tests. The hosted demo was also verified with all three tools in one live run.

## AI audit summary

I used ChatGPT to draft the tools, server, and client loop. The first live order lookup failed. I added the database columns and currency units to the SQL tool description, and the same prompt then returned the expected result. I also used Codex in VS Code to resolve Pylance diagnostics in the agent loop and math evaluator. See [ai_prompt_log.md](ai_prompt_log.md) for the original prompt, changes, and verification results.

## Demo prompt

> Look up order 4492, get the current weather in Seattle, Washington, and use the math tool to calculate shipping insurance at 3.5% of the order total. Give the insurance amount in dollars.

Order 4492 totals $1,000. The expected insurance amount is **$35.00**. Weather readings vary. Open the MCP Inspector to see the SQL, weather, and math calls.