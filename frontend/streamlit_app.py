import os
import requests
import streamlit as st

st.set_page_config(
    page_title="StormPulse AI — Weather & Storm Prediction Studio",
    page_icon="⛈️",
    layout="centered",
)

# Read backend URL silently from environment / Streamlit secrets (no UI input box)
def get_backend_url() -> str:
    url = os.getenv("BACKEND_API_URL", "").strip()
    if not url:
        try:
            url = str(st.secrets.get("BACKEND_API_URL", "")).strip()
        except Exception:
            url = ""
    if not url:
        url = "http://127.0.0.1:8000"
    return url.rstrip("/")


API_BASE = get_backend_url()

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
        .stButton > button[kind="primary"]:hover {
            background: linear-gradient(135deg, #1e40af 0%, #1d4ed8 100%);
            color: #ffffff;
        }
        .stButton > button[kind="secondary"] {
            background: #ffffff;
            color: #0f766e;
            border: 1.5px solid #0f766e;
            border-radius: 10px;
            font-weight: 600;
            padding: 0.55rem 1rem;
        }
        .stButton > button[kind="secondary"]:hover {
            background: #f0fdfa;
            color: #0f766e;
            border-color: #0f766e;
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
                    resp = requests.get(
                        f"{API_BASE}/api/analysis/{city.strip()}",
                        params={"hours": int(hours)},
                        timeout=30,
                    )
                    data = resp.json()
                    if not resp.ok:
                        st.error(data.get("detail") or "Failed to analyze weather.")
                    else:
                        loc = data.get("location", {})
                        curr = data.get("current_weather", {})
                        an = data.get("analysis", {})

                        st.success(f"Live analysis ready for **{loc.get('name', city)}** ({loc.get('country', '')}) — Next {int(hours)}h")
                        m1, m2, m3 = st.columns(3)
                        m1.metric("Risk Level", str(an.get("risk_level", "N/A")))
                        m2.metric("Risk Score", f"{an.get('risk_score', 'N/A')} / 100")
                        temp_val = curr.get("temperature_2m", curr.get("temperature", "N/A"))
                        m3.metric("Temperature", f"{temp_val} °C")

                        st.info(an.get("summary") or an.get("explanation") or "Analysis completed.")
                except Exception as exc:
                    st.error(f"Could not connect to backend ({API_BASE}): {exc}")

with btn_col2:
    if st.button("Generate PDF", type="secondary", use_container_width=True):
        if not city.strip():
            st.warning("Please enter a city name.")
        else:
            with st.spinner("Generating news-ready PDF report..."):
                try:
                    resp = requests.post(
                        f"{API_BASE}/api/reports/generate/{city.strip()}",
                        params={"hours": int(hours)},
                        timeout=45,
                    )
                    data = resp.json()
                    if not resp.ok:
                        st.error(data.get("detail") or "Failed to generate PDF.")
                    else:
                        filename = data.get("filename")
                        download_url = data.get("download_url")
                        st.success(f"PDF generated: **{filename}**")

                        if filename and download_url:
                            pdf_resp = requests.get(f"{API_BASE}{download_url}", timeout=30)
                            if pdf_resp.ok:
                                st.download_button(
                                    label="⬇️ Download PDF Report",
                                    data=pdf_resp.content,
                                    file_name=filename,
                                    mime="application/pdf",
                                    use_container_width=True,
                                )
                            else:
                                st.warning("PDF generated on server, but could not fetch bytes for download.")
                except Exception as exc:
                    st.error(f"Could not connect to backend ({API_BASE}): {exc}")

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
                resp = requests.post(
                    f"{API_BASE}/api/chat",
                    json={"message": question.strip()},
                    timeout=60,
                )
                data = resp.json()
                answer = data.get("answer") or data.get("details") or data.get("error") or "No response."
                st.markdown(answer)
            except Exception as exc:
                st.error(f"Chat request failed ({API_BASE}): {exc}")