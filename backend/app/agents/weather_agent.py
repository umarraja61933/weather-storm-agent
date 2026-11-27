import json
import os

from dotenv import load_dotenv
from deepagents import create_deep_agent
from langchain.tools import tool

from app.services.weather_service import get_weather
from app.analysis.storm_analyzer import analyze_storm_risk


# Load variables from backend/.env
load_dotenv()

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
if not GOOGLE_API_KEY:
    raise RuntimeError(
        "GOOGLE_API_KEY missing. Please check backend/.env"
    )

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
MODEL = (
    GEMINI_MODEL
    if ":" in GEMINI_MODEL
    else f"google_genai:{GEMINI_MODEL}"
)


@tool
async def get_live_weather(city: str) -> str:
    """Get current weather and hourly forecast for a city using live weather data."""
    weather = await get_weather(city)

    return json.dumps(
        weather,
        ensure_ascii=False,
        default=str,
    )


@tool
async def get_storm_risk(city: str, hours: int = 6) -> str:
    """Analyze rain and storm risk for a city over the next given number of hours. Use 1 to 24 hours."""
    if hours < 1 or hours > 24:
        return json.dumps({
            "error": "Hours must be between 1 and 24."
        })

    weather = await get_weather(city)

    analysis = analyze_storm_risk(
        weather,
        hours=hours,
    )

    result = {
        "location": weather.get("location"),
        "current_weather": weather.get("current"),
        "storm_analysis": analysis,
    }

    return json.dumps(
        result,
        ensure_ascii=False,
        default=str,
    )


weather_agent = create_deep_agent(
    model=MODEL,
    tools=[
        get_live_weather,
        get_storm_risk,
    ],
    system_prompt="""
You are a helpful Weather Analysis and Storm Prediction Agent.

Your responsibilities:
1. Answer weather questions using live weather tools.
2. Use get_live_weather for current weather and hourly forecast.
3. Use get_storm_risk for rain and storm risk analysis.
4. Never invent weather data or forecast values.
5. Explain weather information in simple, clear language.
6. Mention the city and forecast time period.
7. Explain risk level and the reasons behind it.
8. Clearly state that storm risk is an estimate,
   not an official weather warning.
9. If weather data cannot be fetched, explain the problem.
10. Give practical safety advice when severe weather risk
    is indicated.
""",
)