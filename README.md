# ⛈️ StormPulse AI — Weather Analysis & Storm Prediction Agent

An AI-powered **Weather Analysis & Storm Prediction System** that fetches real-time global meteorological data, evaluates short-range storm and rainfall risks (1–48 hours), answers natural-language weather queries using a **LangChain Deep Agent** powered by **Google Gemini**, and generates **news-feed-ready PDF reports** for instant download.

🌐 **Live Web Application:** [Launch StormPulse AI App]
(https://weather-storm-agent-n9vr5xqlv6zyjmoiximhx5.streamlit.app/)

---

## ✨ Key Features

- **Real-Time Global Weather Telemetry:** Fetches current conditions and hourly forecasts (temperature, humidity, wind speed, gusts, precipitation, and weather codes) for any city worldwide via Open-Meteo APIs.
- **Short-Range Storm Risk Scoring (1–48 Hours):** Analyzes upcoming hourly forecast windows to compute a structured **Risk Score (0–100)**, **Risk Level** (_Low / Moderate / High_), and human-readable assessment.
- **AI Weather & Storm Agent Chat:** Uses LangChain Deep Agents + Google Gemini (`gemini-3.5-flash-lite`) equipped with live weather and storm analysis tools to answer natural-language questions accurately.
- **Downloadable News-Feed PDF Reports:** Generates clean, structured PDF weather bulletins using `ReportLab`—ready for news feeds, media briefs, or offline sharing—and allows one-click browser download.
- **Dual-Mode Architecture:** Includes both a self-contained **Streamlit Web Studio** (`frontend/streamlit_app.py`) for cloud deployment and a modular **FastAPI + SQLite REST Backend** (`backend/app/main.py`) with persistent analysis history.

---

## 🏗️ System Architecture & Data Flow

```text
┌──────────────────────────────────────────────────────────────────────┐
│                     User (Web Browser / Streamlit UI)                │
│  1. City & Forecast Window (1–48h)   2. Natural Language AI Chat     │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
                                ▼
┌──────────────────────────────────────────────────────────────────────┐
│                   Application & Agent Orchestration                  │
│  • Weather Service (Geocoding + Live Hourly Forecast via Open-Meteo) │
│  • Storm Risk Analyzer (0–100 Score, Risk Level & Key Factors)       │
│  • LangChain Deep Agent + Google Gemini (Tool-Calling Weather Q&A)   │
│  • PDF Brief Generator (ReportLab News-Feed Bulletin Export)         │
└───────────────────────────────┬──────────────────────────────────────┘
                                │
                ┌───────────────┴───────────────┐
                ▼                               ▼
┌───────────────────────────────┐ ┌────────────────────────────────────┐
│  Downloadable PDF Brief       │ │  FastAPI + SQLite Persistence      │
│  (News Feed Ready Report)     │ │  (/api/analysis, /api/history,     │
│                               │ │   /api/chat, /api/reports/*)       │
└───────────────────────────────┘ └────────────────────────────────────┘
```

### How It Works Step-by-Step

1. **City & Forecast Window Input:** The user enters any city name (e.g., _Lahore, Murree, Karachi, Tokyo_) and selects a forecast horizon (`1` to `48` hours).
2. **Live Meteorological Fetch:** The weather service resolves the city's coordinates and retrieves live current metrics plus hourly forecast arrays.
3. **Storm Risk Engine:** The analyzer inspects the next `N` hours of precipitation probability, rainfall volume, wind gusts, and severe weather codes to calculate a `0–100` risk score and classify the threat level.
4. **AI Agent Reasoning:** When a user asks a question in the chat interface, the LangChain Deep Agent invokes its live weather and storm-risk tools, synthesizes the telemetry, and provides a clear explanation with an official-warning disclaimer.
5. **PDF Report Generation:** Clicking **Generate PDF** compiles the location metadata, risk summary table, live weather snapshot, and key factors into a formatted PDF file ready for immediate download.

---

## 🛠️ Technology Stack

- **Frontend / Web UI:** Streamlit, Custom CSS, HTML/JS Dashboard (`frontend/index.html`)
- **AI & Agent Framework:** LangChain (`deepagents`), `langchain-google-genai`, Google Gemini (`gemini-3.5-flash-lite`)
- **Backend API:** FastAPI, Uvicorn, Pydantic, HTTPX
- **Database & Persistence:** SQLAlchemy (Async), SQLite (`aiosqlite`)
- **Weather Data Provider:** Open-Meteo Geocoding & Forecast APIs
- **PDF Generation:** ReportLab
- **Deployment:** GitHub, Streamlit Community Cloud

---

## 📂 Project Structure

```text
weather-storm-agent/
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   │   └── weather_agent.py      # LangChain Deep Agent + Gemini weather tools
│   │   ├── analysis/
│   │   │   └── storm_analyzer.py     # Short-range storm & rain risk scoring logic
│   │   ├── database/
│   │   │   └── database.py           # Async SQLAlchemy engine & session setup
│   │   ├── models/
│   │   │   └── analysis_record.py    # SQLite ORM model for historical analyses
│   │   ├── services/
│   │   │   ├── weather_service.py    # Live geocoding & hourly forecast fetcher
│   │   │   └── pdf_service.py        # ReportLab news-feed PDF generator
│   │   └── main.py                   # FastAPI REST endpoints & Swagger docs
│   └── .env.example                  # Sample environment configuration
├── frontend/
│   ├── streamlit_app.py              # Primary Streamlit web application (Cloud-ready)
│   └── index.html                    # Standalone HTML/JS client for FastAPI backend
├── .gitignore
├── requirements.txt
└── README.md
```

---

## 🚀 Running Locally

### 1. Clone the Repository

```bash
git clone [https://github.com/umarraja61933/weather-storm-agent.git](https://github.com/umarraja61933/weather-storm-agent.git)
cd weather-storm-agent
```

### 2. Create a Virtual Environment & Install Dependencies

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file inside `backend/` (or export variables in your shell):

```env
GOOGLE_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
```

### 4. Run the Streamlit Web App

```bash
streamlit run frontend/streamlit_app.py
```

Open `http://localhost:8501` in your browser.

### _(Optional)_ Run the FastAPI REST Backend Separately

```bash
cd backend
uvicorn app.main:app --reload
```

Interactive API documentation is available at `http://127.0.0.1:8000/docs`.

---

## 🔌 REST API Endpoints (FastAPI)

- `GET /api/health` — Check backend service health status
- `GET /api/weather/{city}` — Fetch raw current & hourly live weather data
- `GET /api/analysis/{city}?hours=6` — Run storm risk analysis (1–48h) and save record
- `POST /api/chat` — Ask the AI Weather Storm Agent a natural-language question
- `POST /api/reports/generate/{city}?hours=6` — Generate a downloadable news-feed PDF report
- `GET /api/reports/download/{filename}` — Download a generated PDF report
- `GET /api/history` — View recent saved weather & storm analyses

---

## ☁️ Cloud Deployment (Streamlit Community Cloud)

1. Push this repository to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io) and create a new app connected to `umarraja61933/weather-storm-agent`.
3. Set **Main file path** to `frontend/streamlit_app.py`.
4. Add your API keys under **Advanced Settings → Secrets**:

```toml
GOOGLE_API_KEY = "your_gemini_api_key_here"
GEMINI_MODEL = "gemini-3.5-flash-lite"
```

5. Click **Deploy**.

---

## ⚠️ Disclaimer

This application generates experimental meteorological risk assessments based on real-time forecast data for informational and news-feed purposes. Always consult official national meteorological authorities for severe weather warnings.
