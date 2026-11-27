
import httpx


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


async def get_weather(city: str) -> dict:
    """
    Get current weather and hourly forecast for a city
    using the Open-Meteo API.
    """

    city = city.strip()

    if not city:
        raise ValueError("Please enter a city name.")

    async with httpx.AsyncClient(timeout=30.0) as client:

        # Step 1: Find city coordinates
        geo_response = await client.get(
            GEOCODING_URL,
            params={
                "name": city,
                "count": 1,
                "language": "en",
                "format": "json",
            },
        )

        geo_response.raise_for_status()
        geo_data = geo_response.json()

        results = geo_data.get("results", [])

        if not results:
            raise ValueError(f"City '{city}' was not found.")

        place = results[0]

        latitude = place["latitude"]
        longitude = place["longitude"]

        # Step 2: Get weather forecast
        weather_response = await client.get(
            FORECAST_URL,
            params={
                "latitude": latitude,
                "longitude": longitude,
                "timezone": "auto",
                "forecast_days": 2,
                "current": [
                    "temperature_2m",
                    "relative_humidity_2m",
                    "apparent_temperature",
                    "is_day",
                    "precipitation",
                    "rain",
                    "showers",
                    "weather_code",
                    "wind_speed_10m",
                    "wind_gusts_10m",
                ],
                "hourly": [
                    "temperature_2m",
                    "precipitation_probability",
                    "precipitation",
                    "rain",
                    "showers",
                    "weather_code",
                    "wind_speed_10m",
                    "wind_gusts_10m",
                    "relative_humidity_2m",
                ],
            },
        )

        weather_response.raise_for_status()
        weather_data = weather_response.json()

    return {
        "location": {
            "name": place.get("name"),
            "country": place.get("country"),
            "admin1": place.get("admin1"),
            "latitude": latitude,
            "longitude": longitude,
            "timezone": weather_data.get("timezone"),
        },
        "current": weather_data.get("current", {}),
        "hourly": weather_data.get("hourly", {}),
        "hourly_units": weather_data.get("hourly_units", {}),
    }
