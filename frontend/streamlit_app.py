import asyncio
import os
import sys
from pathlib import Path
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

for key in ("GOOGLE_API_KEY", "GEMINI_MODEL"):
    if not os.getenv(key):
        try:
            val = st.secrets.get(key)
            if val:
                os.environ[key] = str(val)
        except Exception:
            pass

from app.agents.weather_agent import weather_agent
from app.analysis.storm_analyzer import analyze_storm_risk
from app.services.pdf_service import generate_weather_report_pdf
from app.services.weather_service import get_weather

st.set_page_config(
    page_title="StormPulse AI — Weather & Storm Prediction Studio",
    page_icon="⛈️",
    layout="centered",
)


def run_async(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def decode_weather_code(code) -> tuple[str, str]:
    """Translate WMO weather code into a human-readable condition and icon."""
    if code is None:
        return "Live Conditions", "🌤️"
    try:
        c = int(code)
    except (ValueError, TypeError):
        return str(code), "🌤️"

    if c == 0:
        return "Clear Sky / Sunny", "☀️"
    if c in (1, 2):
        return "Mostly Clear / Partly Cloudy", "⛅"
    if c == 3:
        return "Overcast / Cloudy", "☁️"
    if c in (45, 48):
        return "Fog / Mist", "🌫️"
    if c in (51, 53, 55, 56, 57):
        return "Light Drizzle", "🌦️"
    if c in (61, 63, 65, 66, 67, 80, 81, 82):
        return "Rain / Showers", "🌧️"
    if c in (71, 73, 75, 77, 85, 86):
        return "Snowfall", "❄️"
    if c in (95, 96, 99):
        return "Thunderstorm / Severe Storm", "⛈️"
    return f"Weather Code {c}", "🌤️"


def get_risk_colors(level: str) -> tuple[str, str, str]:
    """Return (bg_color, text_color, border_color) based on storm risk level."""
    lv = str(level).lower()
    if "high" in lv or "severe" in lv or "extreme" in lv:
        return "#fef2f2", "#b91c1c", "#fecaca"
    if "mod" in lv or "med" in lv:
        return "#fffbeb", "#b45309", "#fde68a"
    return "#ecfdf5", "#047857", "#a7f3d0"


def build_detailed_summary(
    city_name: str,
    country: str,
    hours: int,
    condition_text: str,
    temp,
    humidity,
    wind,
    pressure,
    precip,
    risk_level: str,
    risk_score,
    base_summary: str,
    factors: list,
) -> str:
    """Create a rich, meteorologist-style weather & storm briefing."""
    place = f"{city_name}, {country}".strip(", ")
    temp_str = f"{temp}°C" if temp != "N/A" else "N/A"
    hum_str = f"{humidity}%" if humidity != "N/A" else "N/A"
    wind_str = f"{wind} km/h" if wind != "N/A" else "N/A"
    pres_str = f"{pressure} hPa" if pressure != "N/A" else "N/A"
    precip_str = f"{precip} mm" if precip != "N/A" else "0.0 mm"

    lines = [
        f"**Current Conditions in {place}:** Currently experiencing **{condition_text}** with an ambient temperature of **{temp_str}**, relative humidity at **{hum_str}**, surface wind speed of **{wind_str}**, atmospheric pressure around **{pres_str}**, and current precipitation of **{precip_str}**.",
        f"**Next {hours}-Hour Storm & Rain Outlook:** The overall **Storm & Rain Risk Level is {risk_level}** with a computed **Storm Risk Score of {risk_score}/100**. {base_summary}",
    ]

    if factors:
        clean_factors = "; ".join(str(f) for f in factors)
        lines.append(f"**Key Meteorological Indicators:** {clean_factors}")
    else:
        if str(risk_level).lower() == "low":
            lines.append(
                "**Key Meteorological Indicators:** Atmospheric conditions remain stable with no convective storm cells, heavy rainfall, or hazardous wind gusts projected in this forecast window."
            )

    return "\n\n".join(lines)


st.markdown(
    """
    <style>
        .stApp {
            background: linear-gradient(180deg, #f8fafc 0%, #eef2ff 55%, #f8fafc 100%);
        }
        .hero-card {
            background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 60%, #0f766e 100%);
            color: #ffffff;
            padding: 24px 26px;
            border-radius: 18px;
            margin-bottom: 18px;
            box-shadow: 0 12px 28px rgba(15, 23, 42, 0.16);
        }
        .hero-pill {
            display: inline-block;
            background: rgba(255, 255, 255, 0.14);
            border: 1px solid rgba(255, 255, 255, 0.25);
            color: #e0f2fe;
            font-size: 12px;
            font-weight: 600;
            padding: 4px 12px;
            border-radius: 999px;
            margin-bottom: 10px;
        }
        .hero-title {
            font-size: 26px;
            font-weight: 800;
            margin: 0 0 6px 0;
            letter-spacing: -0.02em;
        }
        .hero-sub {
            font-size: 14px;
            color: #cbd5e1;
            margin: 0;
        }
        .section-title {
            font-size: 19px;
            font-weight: 700;
            color: #0f172a;
            margin-top: 6px;
            margin-bottom: 4px;
        }
        .weather-banner {
            background: #ffffff;
            border: 1px solid #dbeafe;
            border-left: 5px solid #2563eb;
            border-radius: 14px;
            padding: 16px 20px;
            margin: 14px 0;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05);
        }
        .wb-left h3 {
            margin: 0 0 4px 0;
            font-size: 18px;
            color: #0f172a;
        }
        .wb-left p {
            margin: 0;
            font-size: 13px;
            color: #475569;
        }
        .wb-right {
            text-align: right;
        }
        .wb-temp {
            font-size: 26px;
            font-weight: 800;
            color: #1e3a8a;
            line-height: 1.1;
        }
        .wb-cond {
            font-size: 13px;
            font-weight: 600;
            color: #0f766e;
            margin-top: 3px;
        }
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 12px;
            margin-bottom: 14px;
        }
        @media (max-width: 640px) {
            .kpi-grid {
                grid-template-columns: 1fr;
            }
        }
        .kpi-card {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 14px;
            padding: 14px 16px;
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.04);
        }
        .kpi-label {
            font-size: 12px;
            font-weight: 600;
            color: #64748b;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            margin-bottom: 6px;
        }
        .kpi-value {
            font-size: 21px;
            font-weight: 800;
            color: #0f172a;
            line-height: 1.2;
            word-break: break-word;
        }
        .kpi-sub {
            font-size: 12px;
            color: #475569;
            margin-top: 4px;
        }
        .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #1d4ed8 0%, #2563eb 100%);
            color: #ffffff;
            border: none;
            border-radius: 10px;
            font-weight: 600;
            padding: 0.55rem 1rem;
        }
        .stButton > button[kind="secondary"] {
            background: #ffffff;
            color: #0f766e;
            border: 1.5px solid #0f766e;
            border-radius: 10px;
            font-weight: 600;
            padding: 0.55rem 1rem;
        }
    </style>
    <div class="hero-card">
        <div class="hero-pill">⚡ AI Weather Intelligence • News Feed Briefs</div>
        <div class="hero-title">⛈️ Weather Analysis &amp; Storm Prediction Agent</div>
        <div class="hero-sub">Global live weather • Short-range storm risk scoring • AI agent Q&amp;A • Downloadable PDF reports</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Section 1: City Analysis & PDF Report ---
st.markdown('<div class="section-title">1. City Storm Analysis &amp; PDF Report</div>', unsafe_allow_html=True)
st.caption("Select any city worldwide and forecast window (1–48 hours) to analyze storm risk or generate a news-ready PDF.")

col1, col2 = st.columns([3, 1])
with col1:
    city = st.text_input("City Name", value="Murree", placeholder="e.g., Lahore, Karachi, Murree, Tokyo")
with col2:
    hours = st.number_input("Forecast Hours", min_value=1, max_value=48, value=6)

btn_col1, btn_col2 = st.columns(2)

with btn_col1:
    if st.button("Analyze Weather", type="primary", use_container_width=True):
        if not city.strip():
            st.warning("Please enter a city name.")
        else:
            with st.spinner("Fetching live weather & storm analysis..."):
                try:
                    weather = run_async(get_weather(city.strip()))
                    an = analyze_storm_risk(weather=weather, hours=int(hours))
                    loc = weather.get("location", {})
                    curr = weather.get("current", {})

                    city_label = loc.get("name", city.strip())
                    country_label = loc.get("country", "")
                    lat = loc.get("latitude", "")
                    lon = loc.get("longitude", "")

                    temp_val = curr.get("temperature_2m", curr.get("temperature", "N/A"))
                    hum_val = curr.get("relative_humidity_2m", curr.get("humidity", "N/A"))
                    wind_val = curr.get("wind_speed_10m", curr.get("wind_speed", "N/A"))
                    pres_val = curr.get("surface_pressure", curr.get("pressure_msl", "N/A"))
                    precip_val = curr.get("precipitation", 0.0)
                    w_code = curr.get("weather_code")
                    cond_text, cond_icon = decode_weather_code(w_code)

                    risk_level = str(an.get("risk_level", "Low"))
                    risk_score = an.get("risk_score", 0)
                    bg_c, txt_c, brd_c = get_risk_colors(risk_level)

                    coord_str = f"Lat {lat}, Lon {lon} • " if lat != "" and lon != "" else ""

                    # Top Weather Condition Banner
                    st.markdown(
                        f"""
                        <div class="weather-banner">
                            <div class="wb-left">
                                <h3>📍 {city_label}{f', {country_label}' if country_label else ''}</h3>
                                <p>{coord_str}Forecast Window: Next <strong>{int(hours)} Hours</strong></p>
                            </div>
                            <div class="wb-right">
                                <div class="wb-temp">{cond_icon} {temp_val} °C</div>
                                <div class="wb-cond">{cond_text}</div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                    # 6 Full-Width Weather & Storm Cards (No Truncation)
                    st.markdown(
                        f"""
                        <div class="kpi-grid">
                            <div class="kpi-card" style="background:{bg_c}; border-color:{brd_c};">
                                <div class="kpi-label" style="color:{txt_c};">Storm &amp; Rain Risk</div>
                                <div class="kpi-value" style="color:{txt_c};">{risk_level} Risk</div>
                                <div class="kpi-sub" style="color:{txt_c};">Next {int(hours)}h severe weather threat</div>
                            </div>
                            <div class="kpi-card">
                                <div class="kpi-label">Storm Risk Score</div>
                                <div class="kpi-value">{risk_score} / 100</div>
                                <div class="kpi-sub">0 = Calm • 100 = Severe Storm</div>
                            </div>
                            <div class="kpi-card">
                                <div class="kpi-label">Temperature</div>
                                <div class="kpi-value">{temp_val} °C</div>
                                <div class="kpi-sub">Live ambient air temperature</div>
                            </div>
                            <div class="kpi-card">
                                <div class="kpi-label">Relative Humidity</div>
                                <div class="kpi-value">{hum_val} %</div>
                                <div class="kpi-sub">Moisture &amp; cloud saturation</div>
                            </div>
                            <div class="kpi-card">
                                <div class="kpi-label">Wind Speed</div>
                                <div class="kpi-value">{wind_val} km/h</div>
                                <div class="kpi-sub">10m surface wind velocity</div>
                            </div>
                            <div class="kpi-card">
                                <div class="kpi-label">Pressure &amp; Rain</div>
                                <div class="kpi-value">{pres_val} hPa</div>
                                <div class="kpi-sub">Current Precipitation: {precip_val} mm</div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                    # Rich Meteorologist-Style Assessment
                    base_sum = an.get("summary") or an.get("explanation") or "No severe weather anomalies detected."
                    factors = an.get("factors") or an.get("reasons") or []
                    detailed_report = build_detailed_summary(
                        city_name=city_label,
                        country=country_label,
                        hours=int(hours),
                        condition_text=cond_text,
                        temp=temp_val,
                        humidity=hum_val,
                        wind=wind_val,
                        pressure=pres_val,
                        precip=precip_val,
                        risk_level=risk_level,
                        risk_score=risk_score,
                        base_summary=base_sum,
                        factors=factors,
                    )
                    st.info(detailed_report)

                except Exception as exc:
                    st.error(f"Analysis failed: {exc}")

with btn_col2:
    if st.button("Generate PDF", type="secondary", use_container_width=True):
        if not city.strip():
            st.warning("Please enter a city name.")
        else:
            with st.spinner("Generating news-ready PDF report..."):
                try:
                    weather = run_async(get_weather(city.strip()))
                    an = analyze_storm_risk(weather=weather, hours=int(hours))
                    pdf_path = generate_weather_report_pdf(
                        city=city.strip(),
                        hours=int(hours),
                        weather_data=weather,
                        analysis_data=an,
                    )
                    st.success(f"PDF generated: **{pdf_path.name}**")
                    st.download_button(
                        label="⬇️ Download PDF Report",
                        data=pdf_path.read_bytes(),
                        file_name=pdf_path.name,
                        mime="application/pdf",
                        use_container_width=True,
                    )
                except Exception as exc:
                    st.error(f"PDF generation failed: {exc}")

st.divider()

# --- Section 2: AI Weather Storm Agent Chat ---
st.markdown('<div class="section-title">2. Ask the Weather Storm Agent</div>', unsafe_allow_html=True)
st.caption("Ask natural-language questions about rain, storm risk, or live weather anywhere in the world.")

if "agent_question" not in st.session_state:
    st.session_state.agent_question = "Will it rain in Lahore in the next 6 hours? Explain the storm risk."

q1, q2, q3 = st.columns(3)
with q1:
    if st.button("Lahore 6h Storm", use_container_width=True):
        st.session_state.agent_question = "Will it rain in Lahore in the next 6 hours? Explain the storm risk."
with q2:
    if st.button("Karachi 12h Outlook", use_container_width=True):
        st.session_state.agent_question = "Give current live weather and storm risk for Karachi in the next 12 hours."
with q3:
    if st.button("Tokyo Live Weather", use_container_width=True):
        st.session_state.agent_question = "What is the current live weather in Tokyo and any rain risk in the next 6 hours?"

question = st.text_area(
    "Your Weather Question",
    key="agent_question",
    height=95,
)

if st.button("Ask Agent", type="primary"):
    if not question.strip():
        st.warning("Please enter a question.")
    else:
        with st.spinner("Agent is checking live weather tools..."):
            try:
                result = run_async(
                    weather_agent.ainvoke(
                        {"messages": [{"role": "user", "content": question.strip()}]}
                    )
                )
                messages = result.get("messages", [])
                answer = ""
                for message in reversed(messages):
                    if getattr(message, "type", None) == "ai":
                        content = getattr(message, "content", "")
                        if isinstance(content, str):
                            answer = content
                        elif isinstance(content, list):
                            answer = "\n".join(
                                block.get("text", "")
                                for block in content
                                if isinstance(block, dict) and block.get("type") == "text"
                            )
                        if answer:
                            break
                st.markdown(answer or "The agent could not generate a response.")
            except Exception as exc:
                st.error(f"Agent request failed: {exc}")