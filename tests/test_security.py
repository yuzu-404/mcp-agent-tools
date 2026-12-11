import json

import pytest

from src.server.tools.math_tool import calculate_expression
from src.server.tools.sql_tool import query_database


@pytest.mark.parametrize(
    "query",
    [
        "SELECT 1; SELECT 2",
        "PRAGMA table_info(orders)",
        "SELECT name FROM sqlite_schema",
        "UPDATE orders SET quantity = quantity WHERE 0",
    ],
)
def test_sql_rejects_requests_outside_read_policy(query):
    result = json.loads(query_database(query))
    assert "error" in result

    valid_result = json.loads(
        query_database("SELECT total_cents FROM orders WHERE id = 4492")
    )
    assert valid_result["rows"] == [[100000]]


@pytest.mark.parametrize(
    "expression",
    [
        "sum([1, 2])",
        "(1).real",
        "[1, 2][0]",
        "True",
        "2 ** 21",
    ],
)
def test_math_rejects_unsupported_expressions(expression):
    result = json.loads(calculate_expression(expression))
    assert "error" in result
    assert json.loads(calculate_expression("2 + 2")) == {"result": 4}

def test_sql_rejects_malformed_select():
    result = json.loads(query_database("SELECT ("))
    assert result == {"error": "Invalid SQL statement."}