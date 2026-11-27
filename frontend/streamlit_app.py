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
        div[data-testid="stMetric"] {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            padding: 14px 16px;
            border-radius: 14px;
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.04);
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

                    st.success(f"Live analysis ready for **{loc.get('name', city)}** ({loc.get('country', '')}) — Next {int(hours)}h")
                    m1, m2, m3 = st.columns(3)
                    m1.metric("Risk Level", str(an.get("risk_level", "N/A")))
                    m2.metric("Risk Score", f"{an.get('risk_score', 'N/A')} / 100")
                    temp_val = curr.get("temperature_2m", curr.get("temperature", "N/A"))
                    m3.metric("Temperature", f"{temp_val} °C")

                    st.info(an.get("summary") or an.get("explanation") or "Analysis completed.")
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