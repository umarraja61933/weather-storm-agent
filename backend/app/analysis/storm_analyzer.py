
def _number(value, default=0.0):
    """Convert a value to float safely."""
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def analyze_storm_risk(weather: dict, hours: int = 6) -> dict:
    """
    Analyze the next N hours of forecast data.
    Risk thresholds are preliminary project rules,
    not official meteorological warnings.
    """

    hourly = weather.get("hourly", {})
    times = hourly.get("time", [])

    precipitation_probability = hourly.get(
        "precipitation_probability", []
    )
    precipitation = hourly.get("precipitation", [])
    rain = hourly.get("rain", [])
    showers = hourly.get("showers", [])
    weather_codes = hourly.get("weather_code", [])
    wind_speed = hourly.get("wind_speed_10m", [])
    wind_gusts = hourly.get("wind_gusts_10m", [])

    count = min(hours, len(times))

    if count == 0:
        return {
            "risk_level": "Unknown",
            "risk_score": 0,
            "summary": "Hourly forecast data is unavailable.",
            "reasons": [],
            "forecast_hours": [],
        }

    max_probability = 0
    max_precipitation = 0
    max_rain = 0
    max_showers = 0
    max_wind = 0
    max_gust = 0
    thunderstorm_detected = False
    severe_thunderstorm_detected = False

    reasons = []
    forecast_hours = []

    for i in range(count):
        probability = _number(
            precipitation_probability[i]
            if i < len(precipitation_probability) else 0
        )

        precip = _number(
            precipitation[i]
            if i < len(precipitation) else 0
        )

        rain_value = _number(
            rain[i] if i < len(rain) else 0
        )

        shower_value = _number(
            showers[i] if i < len(showers) else 0
        )

        code = int(_number(
            weather_codes[i] if i < len(weather_codes) else 0
        ))

        wind = _number(
            wind_speed[i] if i < len(wind_speed) else 0
        )

        gust = _number(
            wind_gusts[i] if i < len(wind_gusts) else 0
        )

        max_probability = max(max_probability, probability)
        max_precipitation = max(max_precipitation, precip)
        max_rain = max(max_rain, rain_value)
        max_showers = max(max_showers, shower_value)
        max_wind = max(max_wind, wind)
        max_gust = max(max_gust, gust)

        if code in (95, 96, 99):
            thunderstorm_detected = True

        if code in (96, 99):
            severe_thunderstorm_detected = True

        forecast_hours.append({
            "time": times[i],
            "precipitation_probability_percent": probability,
            "precipitation_mm": precip,
            "rain_mm": rain_value,
            "showers_mm": shower_value,
            "weather_code": code,
            "wind_speed_kmh": wind,
            "wind_gusts_kmh": gust,
        })

    # Preliminary risk score based on forecast indicators
    score = 0

    if max_probability >= 70:
        score += 2
    elif max_probability >= 40:
        score += 1

    if max_precipitation >= 10:
        score += 2
    elif max_precipitation >= 2:
        score += 1

    if max_gust >= 70:
        score += 2
    elif max_gust >= 45:
        score += 1

    if thunderstorm_detected:
        score += 3

    if severe_thunderstorm_detected:
        score += 2

    # Assign risk level
    if severe_thunderstorm_detected or max_gust >= 90:
        risk_level = "Severe"
    elif thunderstorm_detected or score >= 5:
        risk_level = "High"
    elif score >= 2:
        risk_level = "Moderate"
    else:
        risk_level = "Low"

    # Explain the result
    if max_probability >= 40:
        reasons.append(
            f"Rain probability may reach {max_probability:.0f}%."
        )

    if max_precipitation >= 2:
        reasons.append(
            f"Expected precipitation may reach "
            f"{max_precipitation:.1f} mm in an hour."
        )

    if max_gust >= 45:
        reasons.append(
            f"Wind gusts may reach {max_gust:.0f} km/h."
        )

    if thunderstorm_detected:
        reasons.append(
            "Thunderstorm weather code appears in the forecast."
        )

    if not reasons:
        reasons.append(
            "No major rain or storm indicators detected "
            "in the selected forecast period."
        )

    return {
        "risk_level": risk_level,
        "risk_score": score,
        "analysis_period_hours": count,
        "summary": (
            f"{risk_level} weather risk for the next "
            f"{count} hours."
        ),
        "maximums": {
            "rain_probability_percent": max_probability,
            "precipitation_mm_per_hour": max_precipitation,
            "rain_mm_per_hour": max_rain,
            "showers_mm_per_hour": max_showers,
            "wind_speed_kmh": max_wind,
            "wind_gusts_kmh": max_gust,
        },
        "reasons": reasons,
        "forecast_hours": forecast_hours,
        "note": (
            "This is an experimental forecast-based estimate, "
            "not an official weather warning."
        ),
    }
