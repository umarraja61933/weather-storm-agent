import asyncio
from datetime import datetime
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
    layout="wide",
)


def run_async(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def infer_is_day(time_str: str | None, is_day_val=None) -> bool:
    if is_day_val is not None:
        try:
            return int(is_day_val) == 1
        except (ValueError, TypeError):
            pass
    if time_str:
        try:
            t_part = str(time_str).split("T")[-1][:5]
            hour = int(t_part.split(":")[0])
            return 6 <= hour < 18
        except Exception:
            pass
    now_hour = datetime.now().hour
    return 6 <= now_hour < 18


def decode_weather_code(code, is_day: bool = True) -> tuple[str, str]:
    if code is None:
        return ("Clear Day" if is_day else "Clear Night"), ("☀️" if is_day else "🌙")
    try:
        c = int(code)
    except (ValueError, TypeError):
        return str(code), ("☀️" if is_day else "🌙")

    if c == 0:
        return ("Sunny / Clear" if is_day else "Clear Night"), ("☀️" if is_day else "🌙")
    if c in (1, 2):
        return ("Partly Cloudy" if is_day else "Partly Cloudy Night"), ("⛅" if is_day else "🌥️")
    if c == 3:
        return "Cloudy / Overcast", "☁️"
    if c in (45, 48):
        return "Fog / Mist", "🌫️"
    if c in (51, 53, 55, 56, 57):
        return "Light Drizzle", "🌦️"
    if c in (61, 63, 65, 66, 67, 80, 81, 82):
        return "Rain Showers", "🌧️"
    if c in (71, 73, 75, 77, 85, 86):
        return "Snowfall", "❄️"
    if c in (95, 96, 99):
        return "Thunderstorm", "⛈️"
    return f"Code {c}", ("☀️" if is_day else "🌙")


def get_risk_palette(level: str) -> tuple[str, str, str]:
    lv = str(level).lower()
    if "high" in lv or "severe" in lv or "extreme" in lv:
        return "#3b1116", "#fecaca", "#ef4444"
    if "mod" in lv or "med" in lv:
        return "#3b280c", "#fde68a", "#f59e0b"
    return "#0d2e24", "#a7f3d0", "#10b981"


def extract_hourly_items(weather: dict, hours: int) -> list[dict]:
    hourly = weather.get("hourly") or {}
    times = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or hourly.get("temperature") or []
    codes = hourly.get("weather_code") or []
    precip_probs = hourly.get("precipitation_probability") or []
    precips = hourly.get("precipitation") or []
    winds = hourly.get("wind_speed_10m") or hourly.get("wind_speed") or []
    is_days = hourly.get("is_day") or []

    count = min(int(hours), len(times))
    items = []
    for i in range(count):
        t_raw = str(times[i])
        time_label = t_raw.split("T")[-1][:5] if "T" in t_raw else t_raw[-5:]
        day_flag = infer_is_day(t_raw, is_days[i] if i < len(is_days) else None)
        t_val = temps[i] if i < len(temps) else "—"
        c_val = codes[i] if i < len(codes) else None
        p_prob = precip_probs[i] if i < len(precip_probs) and precip_probs[i] is not None else None
        p_mm = precips[i] if i < len(precips) and precips[i] is not None else 0.0
        w_val = winds[i] if i < len(winds) else "—"

        cond_name, icon = decode_weather_code(c_val, is_day=day_flag)
        rain_tag = f"{p_prob}% rain" if p_prob is not None else f"{p_mm} mm"
        items.append(
            {
                "time": time_label,
                "icon": icon,
                "cond": cond_name,
                "temp": f"{t_val}°C" if t_val != "—" else "—",
                "rain": rain_tag,
                "wind": f"{w_val} km/h" if w_val != "—" else "—",
            }
        )
    return items


def run_agent_query(prompt_text: str) -> str:
    result = run_async(
        weather_agent.ainvoke(
            {"messages": [{"role": "user", "content": prompt_text.strip()}]}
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
    return answer.strip() or "No response generated."


st.markdown(
    """
    <style>
        .stApp {
            background: linear-gradient(160deg, #061122 0%, #0b1f3a 45%, #102a4e 80%, #071426 100%);
            color: #f8fafc;
        }
        .block-container {
            max-width: 1220px !important;
            padding-top: 1.4rem !important;
            padding-bottom: 3rem !important;
        }

        /* Animated Sky & Floating Clouds Hero */
        .sky-hero {
            position: relative;
            overflow: hidden;
            background: linear-gradient(125deg, #0284c7 0%, #1d4ed8 52%, #1e1b4b 100%);
            border: 1px solid rgba(186, 230, 253, 0.28);
            border-radius: 22px;
            padding: 24px 28px;
            margin-bottom: 18px;
            box-shadow: 0 16px 36px rgba(2, 6, 23, 0.5);
        }
        .cloud-layer {
            position: absolute;
            top: 8px;
            left: -25%;
            width: 150%;
            height: 100%;
            pointer-events: none;
            opacity: 0.22;
            animation: driftClouds 26s linear infinite;
        }
        .cloud-layer-slow {
            position: absolute;
            bottom: -10px;
            left: -30%;
            width: 160%;
            height: 90%;
            pointer-events: none;
            opacity: 0.14;
            animation: driftCloudsReverse 38s linear infinite;
        }
        .puff {
            position: absolute;
            background: #ffffff;
            border-radius: 999px;
            filter: blur(2px);
        }
        .p1 { width: 130px; height: 40px; top: 16px; left: 8%; }
        .p2 { width: 170px; height: 46px; top: 46px; left: 36%; }
        .p3 { width: 140px; height: 36px; top: 20px; left: 68%; }
        .p4 { width: 190px; height: 48px; bottom: 8px; left: 22%; }
        .p5 { width: 150px; height: 42px; bottom: 16px; left: 62%; }

        @keyframes driftClouds {
            0% { transform: translateX(0); }
            100% { transform: translateX(22%); }
        }
        @keyframes driftCloudsReverse {
            0% { transform: translateX(18%); }
            100% { transform: translateX(-18%); }
        }

        .hero-content { position: relative; z-index: 2; }
        .hero-badge {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            background: rgba(15, 23, 42, 0.42);
            border: 1px solid rgba(255, 255, 255, 0.25);
            color: #e0f2fe;
            padding: 4px 12px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 600;
            margin-bottom: 8px;
        }
        .hero-title {
            font-size: 27px;
            font-weight: 800;
            color: #ffffff !important;
            margin: 0 0 6px 0;
            letter-spacing: -0.02em;
        }
        .hero-sub {
            font-size: 14px;
            color: #e0f2fe !important;
            margin: 0;
        }

        /* Input & Text Visibility Fixes */
        label, .stCaption, .stMarkdown p {
            color: #e2e8f0 !important;
        }
        .stTextInput input, .stNumberInput input, .stTextArea textarea {
            background-color: #ffffff !important;
            color: #0f172a !important;
            -webkit-text-fill-color: #0f172a !important;
            caret-color: #1d4ed8 !important;
            border: 1.5px solid #cbd5e1 !important;
            border-radius: 10px !important;
            font-size: 14px !important;
            font-weight: 500 !important;
        }
        .stTextInput input:focus, .stNumberInput input:focus, .stTextArea textarea:focus {
            border-color: #38bdf8 !important;
            box-shadow: 0 0 0 3px rgba(56, 189, 248, 0.25) !important;
        }

        /* Buttons & Download Button High Contrast */
        .stButton > button, .stDownloadButton > button {
            border-radius: 11px !important;
            font-weight: 700 !important;
            transition: transform 0.15s ease, box-shadow 0.2s ease !important;
        }
        .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #0284c7 0%, #2563eb 100%) !important;
            color: #ffffff !important;
            -webkit-text-fill-color: #ffffff !important;
            border: none !important;
        }
        .stButton > button[kind="secondary"] {
            background: #134e4a !important;
            color: #ffffff !important;
            -webkit-text-fill-color: #ffffff !important;
            border: 1.5px solid #2dd4bf !important;
        }
        .stDownloadButton > button {
            background: linear-gradient(135deg, #059669 0%, #0d9488 100%) !important;
            color: #ffffff !important;
            -webkit-text-fill-color: #ffffff !important;
            border: 1px solid #6ee7b7 !important;
        }
        .stDownloadButton > button:hover {
            background: linear-gradient(135deg, #047857 0%, #0f766e 100%) !important;
            color: #ffffff !important;
            -webkit-text-fill-color: #ffffff !important;
        }

        /* Live Weather Banner & Horizontal Cards */
        .live-top-bar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 14px;
            background: rgba(15, 23, 42, 0.85);
            border: 1px solid rgba(125, 211, 252, 0.3);
            border-radius: 16px;
            padding: 16px 20px;
            margin: 14px 0;
        }
        .city-title { font-size: 20px; font-weight: 800; color: #ffffff; margin: 0; }
        .city-meta { font-size: 12px; color: #bae6fd; margin-top: 3px; }
        .cond-box { text-align: right; }
        .cond-temp { font-size: 28px; font-weight: 800; color: #ffffff; line-height: 1.1; }
        .cond-label { font-size: 13px; font-weight: 700; color: #7dd3fc; margin-top: 2px; }

        .horiz-grid {
            display: grid;
            grid-template-columns: repeat(6, 1fr);
            gap: 10px;
            margin-bottom: 14px;
        }
        @media (max-width: 1024px) {
            .horiz-grid { grid-template-columns: repeat(3, 1fr); }
        }
        @media (max-width: 600px) {
            .horiz-grid { grid-template-columns: repeat(2, 1fr); }
        }
        .stat-tile {
            background: rgba(15, 23, 42, 0.82);
            border: 1px solid rgba(148, 163, 184, 0.25);
            border-radius: 14px;
            padding: 12px 13px;
            transition: transform 0.2s ease;
        }
        .stat-tile:hover { transform: translateY(-2px); }
        .stat-k { font-size: 11px; font-weight: 700; color: #94a3b8; text-transform: uppercase; }
        .stat-v { font-size: 16px; font-weight: 800; color: #ffffff; margin-top: 4px; }
        .stat-s { font-size: 11px; color: #cbd5e1; margin-top: 2px; }

        .newsletter-box {
            background: rgba(14, 165, 233, 0.14);
            border-left: 4px solid #38bdf8;
            border-radius: 12px;
            padding: 12px 16px;
            margin-bottom: 16px;
            font-size: 14px;
            line-height: 1.5;
            color: #f8fafc;
        }
        .newsletter-tag {
            font-size: 11px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: #7dd3fc;
            margin-bottom: 3px;
        }

        /* Horizontal Hourly Forecast Strip */
        .hourly-strip {
            display: flex;
            flex-direction: row;
            gap: 10px;
            overflow-x: auto;
            padding-bottom: 8px;
            margin-bottom: 10px;
        }
        .hour-card {
            min-width: 116px;
            flex: 0 0 auto;
            background: rgba(15, 23, 42, 0.88);
            border: 1px solid rgba(125, 211, 252, 0.25);
            border-radius: 14px;
            padding: 11px 10px;
            text-align: center;
            transition: transform 0.2s ease, border-color 0.2s ease;
        }
        .hour-card:hover {
            transform: translateY(-3px);
            border-color: #38bdf8;
        }
        .hr-time { font-size: 12px; font-weight: 700; color: #bae6fd; }
        .hr-icon { font-size: 22px; margin: 5px 0; }
        .hr-temp { font-size: 15px; font-weight: 800; color: #ffffff; }
        .hr-cond { font-size: 11px; color: #cbd5e1; margin-top: 2px; }
        .hr-rain { font-size: 11px; font-weight: 600; color: #7dd3fc; margin-top: 4px; }
        .hr-wind { font-size: 10px; color: #94a3b8; margin-top: 2px; }

        .chat-answer-card {
            background: rgba(15, 23, 42, 0.88);
            border: 1px solid rgba(125, 211, 252, 0.28);
            border-radius: 14px;
            padding: 16px 18px;
            margin-top: 12px;
            color: #f8fafc;
        }
    </style>

    <div class="sky-hero">
        <div class="cloud-layer">
            <div class="puff p1"></div>
            <div class="puff p2"></div>
            <div class="puff p3"></div>
        </div>
        <div class="cloud-layer-slow">
            <div class="puff p4"></div>
            <div class="puff p5"></div>
        </div>
        <div class="hero-content">
            <div class="hero-badge">☁️ Live Sky Telemetry • Storm &amp; Rain Intelligence</div>
            <div class="hero-title">⛈️ StormPulse AI — Weather &amp; Storm Prediction Studio</div>
            <div class="hero-sub">Real-time hourly forecast • Storm &amp; rain risk scoring • AI agent chat • News-feed PDF reports</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Section 1: City Forecast & Storm Risk ---
st.markdown("### 1. City Forecast & Storm Risk")
st.caption("Enter a city and forecast hours (1–48) to view live weather, hourly forecast, storm/rain risk, or generate a PDF.")

c_city, c_hrs, c_btn1, c_btn2 = st.columns([3, 1, 1.3, 1.3], vertical_alignment="bottom")
with c_city:
    city = st.text_input("City Name", value="Murree", placeholder="Lahore, Karachi, Murree, Tokyo")
with c_hrs:
    hours = st.number_input("Forecast Hours", min_value=1, max_value=48, value=6)
with c_btn1:
    analyze_clicked = st.button("Analyze Weather", type="primary", use_container_width=True)
with c_btn2:
    pdf_clicked = st.button("Generate PDF", type="secondary", use_container_width=True)

if "last_analysis" not in st.session_state:
    st.session_state.last_analysis = None

if analyze_clicked:
    if not city.strip():
        st.warning("Please enter a city name.")
    else:
        with st.spinner("Fetching live forecast & storm risk..."):
            try:
                weather = run_async(get_weather(city.strip()))
                an = analyze_storm_risk(weather=weather, hours=int(hours))
                st.session_state.last_analysis = {
                    "city_input": city.strip(),
                    "hours": int(hours),
                    "weather": weather,
                    "analysis": an,
                }
            except Exception as exc:
                st.error(f"Analysis failed: {exc}")

if st.session_state.last_analysis:
    payload = st.session_state.last_analysis
    weather = payload["weather"]
    an = payload["analysis"]
    hrs_val = payload["hours"]

    loc = weather.get("location", {})
    curr = weather.get("current", {})

    city_name = loc.get("name", payload["city_input"])
    country_name = loc.get("country", "")
    temp_val = curr.get("temperature_2m", curr.get("temperature", "N/A"))
    hum_val = curr.get("relative_humidity_2m", curr.get("humidity", "N/A"))
    wind_val = curr.get("wind_speed_10m", curr.get("wind_speed", "N/A"))
    pres_val = curr.get("surface_pressure", curr.get("pressure_msl", "N/A"))
    precip_val = curr.get("precipitation", 0.0)
    w_code = curr.get("weather_code")
    day_now = infer_is_day(curr.get("time"), curr.get("is_day"))
    cond_name, cond_icon = decode_weather_code(w_code, is_day=day_now)

    risk_level = str(an.get("risk_level", "Low"))
    risk_score = an.get("risk_score", 0)
    bg_c, txt_c, brd_c = get_risk_palette(risk_level)

    temp_disp = f"{temp_val} °C" if temp_val != "N/A" else "N/A"
    hum_disp = f"{hum_val} %" if hum_val != "N/A" else "N/A"
    wind_disp = f"{wind_val} km/h" if wind_val != "N/A" else "N/A"
    pres_disp = f"{pres_val} hPa" if pres_val != "N/A" else "N/A"
    precip_disp = f"{precip_val} mm"

    banner_html = (
        f'<div class="live-top-bar">'
        f'<div>'
        f'<div class="city-title">📍 {city_name}{f", {country_name}" if country_name else ""}</div>'
        f'<div class="city-meta">Next {hrs_val}-Hour Storm &amp; Rain Window • Live Telemetry</div>'
        f'</div>'
        f'<div class="cond-box">'
        f'<div class="cond-temp">{cond_icon} {temp_disp}</div>'
        f'<div class="cond-label">{cond_name}</div>'
        f'</div>'
        f'</div>'
    )
    st.markdown(banner_html, unsafe_allow_html=True)

    grid_html = (
        f'<div class="horiz-grid">'
        f'<div class="stat-tile" style="background:{bg_c}; border-color:{brd_c};">'
        f'<div class="stat-k" style="color:{txt_c};">Storm &amp; Rain Risk</div>'
        f'<div class="stat-v" style="color:{txt_c};">{risk_level}</div>'
        f'<div class="stat-s" style="color:{txt_c};">Next {hrs_val}h threat</div>'
        f'</div>'
        f'<div class="stat-tile">'
        f'<div class="stat-k">Storm Score</div>'
        f'<div class="stat-v">{risk_score} / 100</div>'
        f'<div class="stat-s">0 = Calm • 100 = Storm</div>'
        f'</div>'
        f'<div class="stat-tile">'
        f'<div class="stat-k">Condition</div>'
        f'<div class="stat-v">{cond_icon} {cond_name}</div>'
        f'<div class="stat-s">Current sky status</div>'
        f'</div>'
        f'<div class="stat-tile">'
        f'<div class="stat-k">Humidity</div>'
        f'<div class="stat-v">{hum_disp}</div>'
        f'<div class="stat-s">Air moisture</div>'
        f'</div>'
        f'<div class="stat-tile">'
        f'<div class="stat-k">Wind &amp; Rain</div>'
        f'<div class="stat-v">{wind_disp}</div>'
        f'<div class="stat-s">Rain: {precip_disp}</div>'
        f'</div>'
        f'<div class="stat-tile">'
        f'<div class="stat-k">Pressure</div>'
        f'<div class="stat-v">{pres_disp}</div>'
        f'<div class="stat-s">Surface pressure</div>'
        f'</div>'
        f'</div>'
    )
    st.markdown(grid_html, unsafe_allow_html=True)

    short_note = an.get("summary") or an.get("explanation") or "No severe storm or rain alert."
    brief_html = (
        f'<div class="newsletter-box">'
        f'<div class="newsletter-tag">📰 Weather Dispatch • Next {hrs_val} Hours</div>'
        f'<strong>{city_name} ({cond_name}, {temp_disp}):</strong> Storm &amp; rain risk is '
        f'<strong>{risk_level}</strong> (Score: <strong>{risk_score}/100</strong>). {short_note}'
        f'</div>'
    )
    st.markdown(brief_html, unsafe_allow_html=True)

    hourly_items = extract_hourly_items(weather, hrs_val)
    if hourly_items:
        st.markdown(f"**🕒 Hourly Forecast (Next {len(hourly_items)} Hours)**")
        cards_joined = "".join(
            f'<div class="hour-card">'
            f'<div class="hr-time">{item["time"]}</div>'
            f'<div class="hr-icon">{item["icon"]}</div>'
            f'<div class="hr-temp">{item["temp"]}</div>'
            f'<div class="hr-cond">{item["cond"]}</div>'
            f'<div class="hr-rain">💧 {item["rain"]}</div>'
            f'<div class="hr-wind">💨 {item["wind"]}</div>'
            f'</div>'
            for item in hourly_items
        )
        st.markdown(f'<div class="hourly-strip">{cards_joined}</div>', unsafe_allow_html=True)

if pdf_clicked:
    if not city.strip():
        st.warning("Please enter a city name.")
    else:
        with st.spinner("Generating news-ready PDF..."):
            try:
                weather = run_async(get_weather(city.strip()))
                an = analyze_storm_risk(weather=weather, hours=int(hours))
                pdf_path = generate_weather_report_pdf(
                    city=city.strip(),
                    hours=int(hours),
                    weather_data=weather,
                    analysis_data=an,
                )
                st.success(f"PDF Ready: **{pdf_path.name}**")
                st.download_button(
                    label="⬇️ Download PDF Report",
                    data=pdf_path.read_bytes(),
                    file_name=pdf_path.name,
                    mime="application/pdf",
                )
            except Exception as exc:
                st.error(f"PDF generation failed: {exc}")

st.divider()

# --- Section 2: AI Weather Storm Agent Chat (Enter + Button Both Supported) ---
st.markdown("### 2. Ask the Weather Storm Agent")
st.caption("Type your question and press Enter or click Ask Agent.")

if "agent_question" not in st.session_state:
    st.session_state.agent_question = "Will it rain in Lahore in the next 6 hours? Explain the storm risk."
if "agent_reply" not in st.session_state:
    st.session_state.agent_reply = ""
if "last_asked_question" not in st.session_state:
    st.session_state.last_asked_question = ""


def trigger_agent_from_input():
    q = st.session_state.get("agent_question", "").strip()
    if q:
        st.session_state.last_asked_question = q
        st.session_state.agent_reply = run_agent_query(q)


p1, p2, p3 = st.columns(3)
with p1:
    if st.button("Lahore 6h Storm", use_container_width=True):
        st.session_state.agent_question = "Will it rain in Lahore in the next 6 hours? Explain the storm risk."
        trigger_agent_from_input()
with p2:
    if st.button("Karachi 12h Outlook", use_container_width=True):
        st.session_state.agent_question = "Give current live weather and storm risk for Karachi in the next 12 hours."
        trigger_agent_from_input()
with p3:
    if st.button("Tokyo Live Weather", use_container_width=True):
        st.session_state.agent_question = "What is the current live weather in Tokyo and any rain risk in the next 6 hours?"
        trigger_agent_from_input()

st.text_input(
    "Your Weather Question (Press Enter or click Ask Agent)",
    key="agent_question",
    on_change=trigger_agent_from_input,
)

if st.button("Ask Agent", type="primary"):
    q_text = st.session_state.get("agent_question", "").strip()
    if not q_text:
        st.warning("Please enter a question.")
    else:
        with st.spinner("Agent is checking live weather..."):
            try:
                st.session_state.last_asked_question = q_text
                st.session_state.agent_reply = run_agent_query(q_text)
            except Exception as exc:
                st.error(f"Agent request failed: {exc}")

if st.session_state.agent_reply:
    with st.chat_message("user"):
        st.write(st.session_state.last_asked_question)
    with st.chat_message("assistant"):
        st.markdown(st.session_state.agent_reply)