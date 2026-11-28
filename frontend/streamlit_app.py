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
    layout="wide",
)


def run_async(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def decode_weather_code(code) -> tuple[str, str]:
    if code is None:
        return "Live Sky", "🌤️"
    try:
        c = int(code)
    except (ValueError, TypeError):
        return str(code), "🌤️"

    if c == 0:
        return "Sunny / Clear", "☀️"
    if c in (1, 2):
        return "Partly Cloudy", "⛅"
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
    return f"Code {c}", "🌤️"


def get_risk_colors(level: str) -> tuple[str, str, str]:
    lv = str(level).lower()
    if "high" in lv or "severe" in lv or "extreme" in lv:
        return "rgba(239, 68, 68, 0.16)", "#fecaca", "#f87171"
    if "mod" in lv or "med" in lv:
        return "rgba(245, 158, 11, 0.16)", "#fde68a", "#fbbf24"
    return "rgba(16, 185, 129, 0.16)", "#a7f3d0", "#34d399"


def extract_hourly_items(weather: dict, hours: int) -> list[dict]:
    hourly = weather.get("hourly") or {}
    times = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or hourly.get("temperature") or []
    codes = hourly.get("weather_code") or []
    precip_probs = hourly.get("precipitation_probability") or []
    precips = hourly.get("precipitation") or []
    winds = hourly.get("wind_speed_10m") or hourly.get("wind_speed") or []

    count = min(int(hours), len(times))
    items = []
    for i in range(count):
        t_raw = str(times[i])
        time_label = t_raw.split("T")[-1][:5] if "T" in t_raw else t_raw[-5:]
        t_val = temps[i] if i < len(temps) else "—"
        c_val = codes[i] if i < len(codes) else None
        p_prob = precip_probs[i] if i < len(precip_probs) and precip_probs[i] is not None else None
        p_mm = precips[i] if i < len(precips) and precips[i] is not None else 0.0
        w_val = winds[i] if i < len(winds) else "—"

        cond_name, icon = decode_weather_code(c_val)
        rain_tag = f"{p_prob}% rain" if p_prob is not None else f"{p_mm}mm"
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


st.markdown(
    """
    <style>
        .stApp {
            background: linear-gradient(160deg, #071326 0%, #0d2342 42%, #13315c 75%, #0a192f 100%);
            color: #f8fafc;
        }
        .block-container {
            max-width: 1220px !important;
            padding-top: 1.5rem !important;
            padding-bottom: 3rem !important;
        }

        /* Animated Sky & Floating Clouds Hero */
        .sky-hero {
            position: relative;
            overflow: hidden;
            background: linear-gradient(125deg, #0ea5e9 0%, #2563eb 48%, #1e1b4b 100%);
            border: 1px solid rgba(255, 255, 255, 0.22);
            border-radius: 22px;
            padding: 26px 30px;
            margin-bottom: 20px;
            box-shadow: 0 18px 40px rgba(2, 6, 23, 0.45);
        }
        .cloud-layer {
            position: absolute;
            top: 10px;
            left: -25%;
            width: 150%;
            height: 100%;
            pointer-events: none;
            opacity: 0.24;
            animation: driftClouds 26s linear infinite;
        }
        .cloud-layer-slow {
            position: absolute;
            bottom: -10px;
            left: -30%;
            width: 160%;
            height: 90%;
            pointer-events: none;
            opacity: 0.15;
            animation: driftCloudsReverse 38s linear infinite;
        }
        .puff {
            position: absolute;
            background: #ffffff;
            border-radius: 999px;
            filter: blur(2px);
        }
        .p1 { width: 130px; height: 42px; top: 18px; left: 8%; }
        .p2 { width: 170px; height: 48px; top: 48px; left: 36%; }
        .p3 { width: 140px; height: 38px; top: 22px; left: 68%; }
        .p4 { width: 190px; height: 50px; bottom: 10px; left: 22%; }
        .p5 { width: 150px; height: 44px; bottom: 18px; left: 62%; }

        @keyframes driftClouds {
            0% { transform: translateX(0); }
            100% { transform: translateX(22%); }
        }
        @keyframes driftCloudsReverse {
            0% { transform: translateX(18%); }
            100% { transform: translateX(-18%); }
        }
        @keyframes pulseGlow {
            0%, 100% { box-shadow: 0 0 0 0 rgba(56, 189, 248, 0.45); }
            50% { box-shadow: 0 0 18px 4px rgba(56, 189, 248, 0.22); }
        }

        .hero-content { position: relative; z-index: 2; }
        .hero-badge {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            background: rgba(15, 23, 42, 0.35);
            border: 1px solid rgba(255, 255, 255, 0.28);
            color: #e0f2fe;
            padding: 5px 13px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 600;
            margin-bottom: 10px;
            animation: pulseGlow 3s ease-in-out infinite;
        }
        .hero-title {
            font-size: 28px;
            font-weight: 800;
            color: #ffffff;
            margin: 0 0 6px 0;
            letter-spacing: -0.02em;
        }
        .hero-sub {
            font-size: 14px;
            color: #e0f2fe;
            margin: 0;
        }

        /* Glass Dashboard Panels */
        .glass-panel {
            background: rgba(15, 23, 42, 0.72);
            backdrop-filter: blur(14px);
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-radius: 20px;
            padding: 20px 22px;
            margin-bottom: 18px;
            box-shadow: 0 12px 30px rgba(2, 6, 23, 0.35);
        }
        .panel-heading {
            font-size: 18px;
            font-weight: 700;
            color: #ffffff;
            margin: 0 0 12px 0;
            display: flex;
            align-items: center;
            justify-content: space-between;
        }

        /* Horizontal Live Summary & Metrics */
        .live-top-bar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 14px;
            background: linear-gradient(90deg, rgba(37, 99, 235, 0.25) 0%, rgba(14, 165, 233, 0.16) 100%);
            border: 1px solid rgba(125, 211, 252, 0.28);
            border-radius: 16px;
            padding: 16px 20px;
            margin-bottom: 14px;
        }
        .city-title { font-size: 20px; font-weight: 800; color: #ffffff; margin: 0; }
        .city-meta { font-size: 12px; color: #bae6fd; margin-top: 3px; }
        .cond-box { text-align: right; }
        .cond-temp { font-size: 28px; font-weight: 800; color: #ffffff; line-height: 1.1; }
        .cond-label { font-size: 13px; font-weight: 600; color: #7dd3fc; }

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
            background: rgba(30, 41, 59, 0.78);
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-radius: 14px;
            padding: 12px 13px;
            transition: transform 0.2s ease, border-color 0.2s ease;
        }
        .stat-tile:hover {
            transform: translateY(-2px);
            border-color: rgba(56, 189, 248, 0.55);
        }
        .stat-k { font-size: 11px; font-weight: 600; color: #94a3b8; text-transform: uppercase; }
        .stat-v { font-size: 17px; font-weight: 800; color: #ffffff; margin-top: 4px; }
        .stat-s { font-size: 11px; color: #cbd5e1; margin-top: 2px; }

        /* Newsletter Brief Box */
        .newsletter-box {
            background: rgba(2, 132, 199, 0.14);
            border-left: 4px solid #38bdf8;
            border-radius: 12px;
            padding: 13px 16px;
            margin-bottom: 16px;
            font-size: 14px;
            line-height: 1.55;
            color: #f1f5f9;
        }
        .newsletter-tag {
            font-size: 11px;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: #7dd3fc;
            margin-bottom: 4px;
        }

        /* Horizontal Hourly Forecast Strip */
        .hourly-strip {
            display: flex;
            gap: 10px;
            overflow-x: auto;
            padding-bottom: 8px;
            scrollbar-width: thin;
            scrollbar-color: #38bdf8 rgba(15, 23, 42, 0.5);
        }
        .hour-card {
            min-width: 112px;
            flex: 0 0 auto;
            background: rgba(30, 41, 59, 0.85);
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-radius: 14px;
            padding: 11px 10px;
            text-align: center;
            transition: transform 0.2s ease, background 0.2s ease;
        }
        .hour-card:hover {
            transform: translateY(-3px);
            background: rgba(37, 99, 235, 0.28);
            border-color: #38bdf8;
        }
        .hr-time { font-size: 12px; font-weight: 700; color: #bae6fd; }
        .hr-icon { font-size: 22px; margin: 5px 0; }
        .hr-temp { font-size: 15px; font-weight: 800; color: #ffffff; }
        .hr-cond { font-size: 11px; color: #cbd5e1; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
        .hr-rain { font-size: 11px; font-weight: 600; color: #7dd3fc; margin-top: 4px; }
        .hr-wind { font-size: 10px; color: #94a3b8; margin-top: 2px; }

        label, .stMarkdown p, .stCaption { color: #e2e8f0 !important; }
        .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #0284c7 0%, #2563eb 100%);
            color: #ffffff;
            border: none;
            border-radius: 11px;
            font-weight: 600;
        }
        .stButton > button[kind="secondary"] {
            background: rgba(15, 23, 42, 0.65);
            color: #5eead4;
            border: 1.5px solid #14b8a6;
            border-radius: 11px;
            font-weight: 600;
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

# --- Top Controls Bar (Horizontal) ---
st.markdown('<div class="glass-panel">', unsafe_allow_html=True)
st.markdown('<div class="panel-heading"><span>1. City Forecast &amp; Storm Risk</span><span style="font-size:12px;color:#7dd3fc;">1–48 Hours</span></div>', unsafe_allow_html=True)

c_city, c_hrs, c_btn1, c_btn2 = st.columns([3, 1, 1.3, 1.3], vertical_alignment="bottom")
with c_city:
    city = st.text_input("City Name", value="Murree", placeholder="Lahore, Karachi, Murree, Tokyo")
with c_hrs:
    hours = st.number_input("Forecast Hours", min_value=1, max_value=48, value=6)
with c_btn1:
    analyze_clicked = st.button("Analyze Weather", type="primary", use_container_width=True)
with c_btn2:
    pdf_clicked = st.button("Generate PDF", type="secondary", use_container_width=True)

if analyze_clicked:
    if not city.strip():
        st.warning("Please enter a city name.")
    else:
        with st.spinner("Fetching live forecast & storm risk..."):
            try:
                weather = run_async(get_weather(city.strip()))
                an = analyze_storm_risk(weather=weather, hours=int(hours))

                loc = weather.get("location", {})
                curr = weather.get("current", {})

                city_name = loc.get("name", city.strip())
                country_name = loc.get("country", "")
                temp_val = curr.get("temperature_2m", curr.get("temperature", "N/A"))
                hum_val = curr.get("relative_humidity_2m", curr.get("humidity", "N/A"))
                wind_val = curr.get("wind_speed_10m", curr.get("wind_speed", "N/A"))
                pres_val = curr.get("surface_pressure", curr.get("pressure_msl", "N/A"))
                precip_val = curr.get("precipitation", 0.0)
                w_code = curr.get("weather_code")
                cond_name, cond_icon = decode_weather_code(w_code)

                risk_level = str(an.get("risk_level", "Low"))
                risk_score = an.get("risk_score", 0)
                bg_c, txt_c, brd_c = get_risk_colors(risk_level)

                temp_disp = f"{temp_val} °C" if temp_val != "N/A" else "N/A"
                hum_disp = f"{hum_val} %" if hum_val != "N/A" else "N/A"
                wind_disp = f"{wind_val} km/h" if wind_val != "N/A" else "N/A"
                pres_disp = f"{pres_val} hPa" if pres_val != "N/A" else "N/A"
                precip_disp = f"{precip_val} mm"

                # Horizontal Header Bar
                st.markdown(
                    f"""
                    <div class="live-top-bar">
                        <div>
                            <div class="city-title">📍 {city_name}{f', {country_name}' if country_name else ''}</div>
                            <div class="city-meta">Next {int(hours)}-Hour Storm &amp; Rain Window • Live Telemetry</div>
                        </div>
                        <div class="cond-box">
                            <div class="cond-temp">{cond_icon} {temp_disp}</div>
                            <div class="cond-label">{cond_name}</div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                # 6-Column Horizontal Metric Strip
                st.markdown(
                    f"""
                    <div class="horiz-grid">
                        <div class="stat-tile" style="background:{bg_c}; border-color:{brd_c};">
                            <div class="stat-k" style="color:{txt_c};">Storm &amp; Rain Risk</div>
                            <div class="stat-v" style="color:{txt_c};">{risk_level}</div>
                            <div class="stat-s" style="color:{txt_c};">Next {int(hours)}h threat</div>
                        </div>
                        <div class="stat-tile">
                            <div class="stat-k">Storm Score</div>
                            <div class="stat-v">{risk_score} / 100</div>
                            <div class="stat-s">0 = Calm • 100 = Storm</div>
                        </div>
                        <div class="stat-tile">
                            <div class="stat-k">Condition</div>
                            <div class="stat-v">{cond_icon} {cond_name}</div>
                            <div class="stat-s">Current sky status</div>
                        </div>
                        <div class="stat-tile">
                            <div class="stat-k">Humidity</div>
                            <div class="stat-v">{hum_disp}</div>
                            <div class="stat-s">Air moisture</div>
                        </div>
                        <div class="stat-tile">
                            <div class="stat-k">Wind &amp; Rain</div>
                            <div class="stat-v">{wind_disp}</div>
                            <div class="stat-s">Rain: {precip_disp}</div>
                        </div>
                        <div class="stat-tile">
                            <div class="stat-k">Pressure</div>
                            <div class="stat-v">{pres_disp}</div>
                            <div class="stat-s">Surface pressure</div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                # Short To-The-Point Newsletter Brief
                short_note = an.get("summary") or an.get("explanation") or "No severe storm or rain alert."
                st.markdown(
                    f"""
                    <div class="newsletter-box">
                        <div class="newsletter-tag">📰 Weather Dispatch • Next {int(hours)} Hours</div>
                        <strong>{city_name} ({cond_name}, {temp_disp}):</strong> Storm &amp; rain risk is <strong>{risk_level}</strong> (Score: <strong>{risk_score}/100</strong>). {short_note}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                # Horizontal Hourly Forecast Cards for Selected Hours
                hourly_items = extract_hourly_items(weather, int(hours))
                if hourly_items:
                    st.markdown(
                        f'<div style="font-size:14px;font-weight:700;color:#e0f2fe;margin-bottom:8px;">🕒 Hourly Forecast (Next {len(hourly_items)} Hours)</div>',
                        unsafe_allow_html=True,
                    )
                    cards_html = "".join(
                        f"""
                        <div class="hour-card">
                            <div class="hr-time">{item['time']}</div>
                            <div class="hr-icon">{item['icon']}</div>
                            <div class="hr-temp">{item['temp']}</div>
                            <div class="hr-cond">{item['cond']}</div>
                            <div class="hr-rain">💧 {item['rain']}</div>
                            <div class="hr-wind">💨 {item['wind']}</div>
                        </div>
                        """
                        for item in hourly_items
                    )
                    st.markdown(f'<div class="hourly-strip">{cards_html}</div>', unsafe_allow_html=True)

            except Exception as exc:
                st.error(f"Analysis failed: {exc}")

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

st.markdown("</div>", unsafe_allow_html=True)

# --- Section 2: AI Weather Agent Chat ---
st.markdown('<div class="glass-panel">', unsafe_allow_html=True)
st.markdown('<div class="panel-heading"><span>2. Ask the Weather Storm Agent</span><span style="font-size:12px;color:#7dd3fc;">AI Q&amp;A</span></div>', unsafe_allow_html=True)

if "agent_question" not in st.session_state:
    st.session_state.agent_question = "Will it rain in Lahore in the next 6 hours? Explain the storm risk."

p1, p2, p3 = st.columns(3)
with p1:
    if st.button("Lahore 6h Storm", use_container_width=True):
        st.session_state.agent_question = "Will it rain in Lahore in the next 6 hours? Explain the storm risk."
with p2:
    if st.button("Karachi 12h Outlook", use_container_width=True):
        st.session_state.agent_question = "Give current live weather and storm risk for Karachi in the next 12 hours."
with p3:
    if st.button("Tokyo Live Weather", use_container_width=True):
        st.session_state.agent_question = "What is the current live weather in Tokyo and any rain risk in the next 6 hours?"

question = st.text_area("Your Weather Question", key="agent_question", height=85)

if st.button("Ask Agent", type="primary"):
    if not question.strip():
        st.warning("Please enter a question.")
    else:
        with st.spinner("Agent is checking live weather..."):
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
                st.markdown(answer or "No response generated.")
            except Exception as exc:
                st.error(f"Agent request failed: {exc}")

st.markdown("</div>", unsafe_allow_html=True)