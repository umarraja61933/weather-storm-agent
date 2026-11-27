from contextlib import asynccontextmanager
from pathlib import Path
import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.weather_agent import weather_agent
from app.analysis.storm_analyzer import analyze_storm_risk
from app.database.database import (
    AsyncSessionLocal,
    close_database,
    create_tables,
)
from app.models.analysis_record import AnalysisRecord
from app.services.pdf_service import REPORTS_DIR, generate_weather_report_pdf
from app.services.weather_service import get_weather


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create database tables when backend starts
    await create_tables()

    yield

    # Close database connection when backend stops
    await close_database()


class ChatRequest(BaseModel):
    message: str = Field(
        min_length=3,
        max_length=1000,
        description="User's weather question",
    )


app = FastAPI(
    title="Weather Analysis and Storm Prediction Agent",
    description="Live weather, storm analysis, history and PDF report API",
    version="1.0.0",
    lifespan=lifespan,
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def home():
    return {
        "message": "Weather Storm Agent backend is running!"
    }


@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "message": "Backend is working correctly.",
    }


@app.get("/api/weather/{city}")
async def weather_by_city(city: str):
    try:
        weather = await get_weather(city)
        return weather

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )

    except httpx.HTTPError:
        raise HTTPException(
            status_code=502,
            detail="Weather service could not be reached. Please try again.",
        )


@app.get("/api/analysis/{city}")
async def analyze_city_weather(
    city: str,
    hours: int = Query(default=6, ge=1, le=48),
):
    try:
        # Fetch live forecast
        weather = await get_weather(city)

        # Analyze forecast
        analysis = analyze_storm_risk(
            weather=weather,
            hours=hours,
        )

        # Save analysis in database
        async with AsyncSessionLocal() as session:
            record = AnalysisRecord(
                city=weather["location"]["name"],
                country=weather["location"].get("country") or "Unknown",
                analysis_hours=hours,
                risk_level=analysis["risk_level"],
                risk_score=analysis["risk_score"],
                analysis_data=analysis,
            )

            session.add(record)
            await session.commit()
            await session.refresh(record)

            record_id = record.id
            saved_at = record.created_at.isoformat()

        return {
            "record_id": record_id,
            "saved_at": saved_at,
            "location": weather["location"],
            "current_weather": weather["current"],
            "analysis": analysis,
            "database_status": "Analysis saved successfully",
        }

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )

    except httpx.HTTPError:
        raise HTTPException(
            status_code=502,
            detail="Weather service could not be reached. Please try again.",
        )


@app.get("/api/history")
async def get_all_history(
    limit: int = Query(default=20, ge=1, le=100),
):
    async with AsyncSessionLocal() as session:
        statement = (
            select(AnalysisRecord)
            .order_by(AnalysisRecord.created_at.desc())
            .limit(limit)
        )

        result = await session.execute(statement)
        records = result.scalars().all()

    return {
        "total_records": len(records),
        "history": [
            {
                "id": record.id,
                "city": record.city,
                "country": record.country,
                "analysis_hours": record.analysis_hours,
                "risk_level": record.risk_level,
                "risk_score": record.risk_score,
                "created_at": record.created_at.isoformat(),
            }
            for record in records
        ],
    }


@app.get("/api/history/{city}")
async def get_city_history(
    city: str,
    limit: int = Query(default=10, ge=1, le=100),
):
    async with AsyncSessionLocal() as session:
        statement = (
            select(AnalysisRecord)
            .where(AnalysisRecord.city.ilike(city))
            .order_by(AnalysisRecord.created_at.desc())
            .limit(limit)
        )

        result = await session.execute(statement)
        records = result.scalars().all()

    return {
        "city": city,
        "total_records": len(records),
        "history": [
            {
                "id": record.id,
                "city": record.city,
                "country": record.country,
                "analysis_hours": record.analysis_hours,
                "risk_level": record.risk_level,
                "risk_score": record.risk_score,
                "analysis_data": record.analysis_data,
                "created_at": record.created_at.isoformat(),
            }
            for record in records
        ],
    }


@app.get("/api/history/record/{record_id}")
async def get_history_record(record_id: int):
    async with AsyncSessionLocal() as session:
        record = await session.get(AnalysisRecord, record_id)

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Analysis record not found.",
        )

    return {
        "id": record.id,
        "city": record.city,
        "country": record.country,
        "analysis_hours": record.analysis_hours,
        "risk_level": record.risk_level,
        "risk_score": record.risk_score,
        "analysis_data": record.analysis_data,
        "created_at": record.created_at.isoformat(),
    }


@app.post("/api/chat")
async def chat_with_weather_agent(request: ChatRequest):
    try:
        result = await weather_agent.ainvoke({
            "messages": [
                {
                    "role": "user",
                    "content": request.message,
                }
            ]
        })

        messages = result.get("messages", [])

        answer = ""

        # Find the latest AI response
        for message in reversed(messages):
            if getattr(message, "type", None) == "ai":
                content = getattr(message, "content", "")

                if isinstance(content, str):
                    answer = content
                elif isinstance(content, list):
                    answer = "\n".join(
                        block.get("text", "")
                        for block in content
                        if isinstance(block, dict)
                        and block.get("type") == "text"
                    )

                if answer:
                    break

        if not answer:
            answer = "The agent could not generate a response."

        return {
            "question": request.message,
            "answer": answer,
            "agent": "Weather Storm Agent",
        }

    except Exception as error:
        return {
            "error": "Weather agent request failed.",
            "details": str(error),
        }


@app.post("/api/reports/generate/{city}")
async def create_weather_pdf_report(
    city: str,
    hours: int = Query(default=6, ge=1, le=48),
):
    try:
        weather = await get_weather(city)
        analysis = analyze_storm_risk(
            weather=weather,
            hours=hours,
        )

        # Save analysis record to SQLite as well
        async with AsyncSessionLocal() as session:
            record = AnalysisRecord(
                city=weather["location"]["name"],
                country=weather["location"].get("country") or "Unknown",
                analysis_hours=hours,
                risk_level=analysis["risk_level"],
                risk_score=analysis["risk_score"],
                analysis_data=analysis,
            )
            session.add(record)
            await session.commit()
            await session.refresh(record)
            record_id = record.id

        pdf_path = generate_weather_report_pdf(
            city=city,
            hours=hours,
            weather_data=weather,
            analysis_data=analysis,
        )

        return {
            "message": "PDF weather report generated successfully.",
            "record_id": record_id,
            "filename": pdf_path.name,
            "download_url": f"/api/reports/download/{pdf_path.name}",
        }

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error),
        )

    except httpx.HTTPError:
        raise HTTPException(
            status_code=502,
            detail="Weather service could not be reached. Please try again.",
        )

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate PDF report: {error}",
        )


@app.get("/api/reports/list")
async def list_generated_reports():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(
        REPORTS_DIR.glob("*.pdf"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return {
        "total_reports": len(files),
        "reports": [
            {
                "filename": f.name,
                "download_url": f"/api/reports/download/{f.name}",
                "size_bytes": f.stat().st_size,
            }
            for f in files
        ],
    }


@app.get("/api/reports/download/{filename}")
async def download_weather_pdf_report(filename: str):
    safe_name = Path(filename).name
    if safe_name != filename or not safe_name.endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Invalid report filename.",
        )

    file_path = (REPORTS_DIR / safe_name).resolve()
    reports_root = REPORTS_DIR.resolve()
    if reports_root not in file_path.parents or not file_path.exists():
        raise HTTPException(
            status_code=404,
            detail="PDF report not found.",
        )

    return FileResponse(
        path=str(file_path),
        media_type="application/pdf",
        filename=safe_name,
    )