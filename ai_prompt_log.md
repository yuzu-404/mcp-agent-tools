# AI Prompt Log

## Initial prompt

You are a Principal AI Agent Architect specializing in tool integration and the Model Context Protocol (MCP).

Build an end-to-end Python 3.11+ system featuring an MCP server with three distinct tools and a client application executing an autonomous function-calling loop.

Architecture Requirements:

1. MCP Server (`src/server/mcp_server.py`) using the official MCP Python SDK (`FastMCP`):

   - `query_database(sql_query: str) -> str`
     - Connects to SQLite (`data/enterprise_ops.db`).
     - Enforces strict read-only safety. Parse the SQL using regular expressions or an AST validator to block DDL/DML statements (DROP, DELETE, UPDATE, INSERT, ALTER, TRUNCATE, ATTACH). Open SQLite with `file:...uri=true?mode=ro`.
   - `get_current_weather(city: str) -> str`
     - Calls a real REST API (e.g., Open-Meteo geocoding and forecast API) asynchronously via `httpx.AsyncClient`.
     - Returns structured temperature, weather conditions, precipitation, and wind speed.
   - `calculate_expression(expression: str) -> str`
     - Evaluates algebraic and arithmetic expressions deterministically.
     - Must not use Python's built-in `eval()` or `exec()`. Parse using `ast.parse` with a visitor pattern allowing only safe operators (+, -, *, /, **, %, parentheses, math functions).

2. MCP Client and Agent Loop (`src/client/agent_loop.py`):

   - Connects to the MCP server via `stdio` transport using `mcp.ClientSession`.
   - Dynamically calls `session.list_tools()` to discover tools and convert MCP tool schemas into standard OpenAI tool definitions.
   - Sends the user prompt and tool definitions to the model, such as `gpt-4o-mini`.
   - If the model returns `tool_calls`, invokes the matching MCP tool via `session.call_tool()`.
   - Appends the result as a `role="tool"` message with the matching `tool_call_id`. Repeats until the model returns a final answer or reaches `max_turns=5`.

3. Error Handling and Typing:

   - Provide type hints, docstrings, and informative tool descriptions so the model knows when to invoke each tool.
   - Tool failures must return formatted error messages to the model instead of crashing the server process.

Provide clean, modular code split into the specified directory files.

Do not optimize for code generation volume. Optimize for the minimum necessary complexity to deliver a correct, secure, and maintainable solution.


## Initial draft

I used ChatGPT to draft the three tool implementations, register them with FastMCP, and build the MCP client and agent loop. I checked each tool before connecting the loop to `gpt-4o-mini`. I later used Codex in VS Code to fix the Pylance diagnostics in the math tool and agent loop.

## Audit and verification

### Finding 1 — The SQL tool description omitted the database schema

The first live run for order 4492 returned a query error. The tool description told the model it could run a read-only SELECT. It provided the table names but omitted the columns and currency units. The terminal did not show the generated SQL, so I could not confirm the exact cause of the failed query.

**Before**

```python
"""Run a read-only SELECT against customers, products, inventory, or orders."""
```

**After**

```python
"""Run one read-only SQLite SELECT against the enterprise database.

Tables and columns:
- customers(id, name)
- products(sku, name, unit_price_cents)
- inventory(city, sku, quantity)
- orders(id, customer_id, sku, quantity, total_cents)

Prices and totals are stored in cents.
"""
```

I reran the same prompt after updating the description. The agent found the order total of 100,000 cents ($1,000) and calculated $35.00 for shipping insurance at 3.5%.

### Finding 2 — The SDK assistant message had a Pylance type mismatch

Pylance flagged the assistant tool-call message passed to `messages.append()` in `agent_loop.py`. The draft serialized each tool call with `model_dump()`, which produced generic dictionaries. The original live run could still complete successfully. The issue was a mismatch with the SDK's declared message type.

**Before**

```python
"tool_calls": [
    call.model_dump(exclude_none=True) for call in message.tool_calls
],
```

**After**

The revised code constructs a `ChatCompletionAssistantMessageParam` explicitly. It keeps each call's ID, function name, and arguments, and sends the tool result back using that same ID as `tool_call_id`.

The math tool also had three type diagnostics because Pylance still saw the value as `object` after the original type check. I used `isinstance()` checks to narrow the type while keeping boolean rejection and the numeric limits.

After the edits, VS Code showed zero problems. The local math example returned 29, and the live order check still returned $35.00.

### Verification results

| Area | Check | Result |
| --- | --- | --- |
| SQLite | Read order 4492 and count the seeded orders | Returned `[[4492, 100000]]` and a count of 8 |
| SQLite | Submit two SELECT statements together and submit a PRAGMA statement | Both returned structured errors |
| SQLite | Try reading SQLite's internal schema table with a SELECT | The authorizer rejected the read |
| Weather | Request current conditions for Seattle, Washington | Returned temperature, conditions, precipitation, and wind speed |
| Math | Check operator precedence and allowed functions | Returned 29 and 13 |
| Math | Check a boolean, an unsupported function, an exponent above the limit, and division by zero | All four returned structured errors |
| MCP discovery | Start the server over stdio and list its tools | Discovered all three tools |
| Agent loop | Use a local stub to verify schema forwarding and tool-call ID matching | The model stub received the schema and the matching `tool_call_id` |
| Agent loop | Have the model stub keep requesting a tool | The loop stopped after five model turns |
| Error handling | Simulate an MCP tool exception | Returned a structured error without exposing exception details |
| Live run | Look up order 4492 and calculate shipping insurance | The terminal recorded two tool requests and the final answer was $35.00 |

### Scope

After reviewing the rubric, I added SQLGlot to parse each candidate query using the SQLite dialect and verify that its AST root is a SELECT. The SQL tool still uses a single-statement check, SQLite’s authorizer, and a read-only connection with mode=ro. I added a test for malformed SQL and reran the full suite. All 15 tests passed.

The math tool uses Python's AST visitor with an allowlist of operators and functions. The checks in this log were manual terminal checks and local stubs. The automated pytest suite is covered in a later assignment step.