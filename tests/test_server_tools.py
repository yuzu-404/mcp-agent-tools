import json

import httpx
import pytest

from src.server.tools import weather_tool
from src.server.tools.math_tool import calculate_expression
from src.server.tools.sql_tool import query_database


def test_sql_returns_seeded_order():
    result = json.loads(
        query_database("SELECT id, total_cents FROM orders WHERE id = 4492")
    )
    assert result["columns"] == ["id", "total_cents"]
    assert result["rows"] == [[4492, 100000]]
    assert result["truncated"] is False


def test_math_respects_operator_precedence():
    result = json.loads(calculate_expression("2 + 3 * (4 - 1) ** 2"))
    assert result == {"result": 29}


@pytest.mark.asyncio
async def test_weather_formats_current_conditions(monkeypatch):
    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/search":
            assert request.url.params["name"] == "Seattle, Washington"
            return httpx.Response(
                200,
                json={"results": [{"latitude": 47.61, "longitude": -122.33}]},
            )

        assert request.url.path == "/v1/forecast"
        assert request.url.params["latitude"] == "47.61"
        assert request.url.params["longitude"] == "-122.33"
        return httpx.Response(
            200,
            json={
                "current": {
                    "temperature_2m": 6.7,
                    "weather_code": 3,
                    "precipitation": 0.0,
                    "wind_speed_10m": 19.7,
                }
            },
        )

    async_client = httpx.AsyncClient

    def mocked_client(*, timeout: float) -> httpx.AsyncClient:
        return async_client(timeout=timeout, transport=httpx.MockTransport(respond))

    monkeypatch.setattr(weather_tool.httpx, "AsyncClient", mocked_client)
    result = json.loads(await weather_tool.get_current_weather(" Seattle,   Washington "))

    assert result == {
        "requested_city": "Seattle, Washington",
        "temperature_c": 6.7,
        "condition": "Overcast",
        "precipitation_mm": 0.0,
        "wind_speed_kmh": 19.7,
    }