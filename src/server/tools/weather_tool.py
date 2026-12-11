import asyncio
import json

import httpx

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
CURRENT_FIELDS = "temperature_2m,weather_code,precipitation,wind_speed_10m"

CONDITIONS = {
    0: "Clear",
    1: "Mostly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Freezing fog",
    **dict.fromkeys((51, 53, 55), "Drizzle"),
    **dict.fromkeys((56, 57), "Freezing drizzle"),
    **dict.fromkeys((61, 63, 65), "Rain"),
    **dict.fromkeys((66, 67), "Freezing rain"),
    **dict.fromkeys((71, 73, 75, 77), "Snow"),
    **dict.fromkeys((80, 81, 82), "Rain showers"),
    **dict.fromkeys((85, 86), "Snow showers"),
    95: "Thunderstorm",
    **dict.fromkeys((96, 99), "Thunderstorm with hail"),
}


async def get_current_weather(city: str) -> str:
    """Get current weather for a city, optionally qualified by state or country."""
    city = " ".join(city.split())
    if not 2 <= len(city) <= 100:
        return json.dumps({"error": "Enter a city name of 2 to 100 characters."})

    try:
        async with asyncio.timeout(10), httpx.AsyncClient(timeout=5) as client:
            search = await client.get(GEOCODING_URL, params={"name": city, "count": 1})
            search.raise_for_status()
            locations = search.json().get("results")
            if not locations:
                return json.dumps({"error": "City not found."})

            location = locations[0]
            forecast = await client.get(
                FORECAST_URL,
                params={
                    "latitude": float(location["latitude"]),
                    "longitude": float(location["longitude"]),
                    "current": CURRENT_FIELDS,
                },
            )
            forecast.raise_for_status()
            current = forecast.json()["current"]
            code = int(current["weather_code"])

            return json.dumps({
                "requested_city": city,
                "temperature_c": float(current["temperature_2m"]),
                "condition": CONDITIONS.get(code, "Unknown"),
                "precipitation_mm": float(current["precipitation"]),
                "wind_speed_kmh": float(current["wind_speed_10m"]),
            }, allow_nan=False)
    except httpx.HTTPStatusError as error:
        if error.response.status_code == 429:
            return json.dumps({"error": "Weather API rate limit reached. Try again later."})
        return json.dumps({"error": "Weather API request failed."})
    except (TimeoutError, httpx.TimeoutException):
        return json.dumps({"error": "Weather API request timed out."})
    except httpx.RequestError:
        return json.dumps({"error": "Weather API is unreachable."})
    except (AttributeError, IndexError, KeyError, OverflowError, TypeError, ValueError):
        return json.dumps({"error": "Weather API returned unexpected data."})