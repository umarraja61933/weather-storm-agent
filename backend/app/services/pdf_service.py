from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


REPORTS_DIR = Path(__file__).resolve().parent.parent.parent / "generated_reports"


def generate_weather_report_pdf(
    city: str,
    hours: int,
    weather_data: dict[str, Any],
    analysis_data: dict[str, Any],
) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    loc = weather_data.get("location", {})
    curr = weather_data.get("current", {})

    city_name = loc.get("name") or city
    country_name = loc.get("country") or "Unknown"
    safe_city = "".join(c if c.isalnum() else "_" for c in city_name).strip("_") or "city"
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    file_path = REPORTS_DIR / f"{safe_city}_{hours}h_weather_report_{timestamp}.pdf"

    doc = SimpleDocTemplate(
        str(file_path),
        pagesize=A4,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CustomTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "CustomSubtitle",
        parent=styles["Normal"],
        fontSize=10,
        textColor=colors.HexColor("#475569"),
        spaceAfter=14,
    )
    heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#1E3A8A"),
        spaceBefore=10,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "BodyTextCustom",
        parent=styles["Normal"],
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=6,
    )
    note_style = ParagraphStyle(
        "DisclaimerStyle",
        parent=styles["Italic"],
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#64748B"),
        spaceBefore=12,
    )

    story: list[Any] = []

    story.append(Paragraph("Weather Analysis & Storm Prediction Brief", title_style))
    story.append(
        Paragraph(
            f"News Feed Bulletin | Location: <b>{city_name}, {country_name}</b> | "
            f"Forecast Window: <b>Next {hours} Hours</b> | Generated (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')}",
            subtitle_style,
        )
    )

    # Storm Risk Summary Table
    story.append(Paragraph("Storm & Rain Risk Summary", heading_style))
    risk_level = str(analysis_data.get("risk_level", "N/A"))
    risk_score = str(analysis_data.get("risk_score", "N/A"))
    summary_text = str(analysis_data.get("summary") or analysis_data.get("explanation") or "See detailed metrics below.")

    risk_table = Table(
        [
            ["Risk Level", "Risk Score", "Forecast Window"],
            [risk_level, f"{risk_score} / 100", f"Next {hours} hours"],
        ],
        colWidths=[1.8 * inch, 1.8 * inch, 2.0 * inch],
    )
    risk_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#F1F5F9")),
                ("TEXTCOLOR", (0, 1), (-1, 1), colors.HexColor("#0F172A")),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(risk_table)
    story.append(Spacer(1, 10))
    story.append(Paragraph(f"<b>Assessment:</b> {summary_text}", body_style))

    # Current Weather Table
    story.append(Paragraph("Current Live Weather Snapshot", heading_style))
    temp_val = curr.get("temperature_2m", curr.get("temperature", "N/A"))
    humidity_val = curr.get("relative_humidity_2m", curr.get("humidity", "N/A"))
    wind_val = curr.get("wind_speed_10m", curr.get("wind_speed", "N/A"))
    precip_val = curr.get("precipitation", "N/A")

    weather_table = Table(
        [
            ["Temperature", "Humidity", "Wind Speed", "Precipitation"],
            [f"{temp_val} °C", f"{humidity_val}%", f"{wind_val} km/h", f"{precip_val} mm"],
        ],
        colWidths=[1.4 * inch, 1.4 * inch, 1.4 * inch, 1.4 * inch],
    )
    weather_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#F0FDFA")),
                ("TEXTCOLOR", (0, 1), (-1, 1), colors.HexColor("#0F172A")),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(weather_table)

    # Reasons / Key Factors if present in analysis_data
    reasons = analysis_data.get("reasons") or analysis_data.get("factors")
    if isinstance(reasons, list) and reasons:
        story.append(Paragraph("Key Contributing Factors", heading_style))
        for item in reasons:
            story.append(Paragraph(f"• {item}", body_style))

    story.append(
        Paragraph(
            "Disclaimer: This report is generated for news feed and informational analysis as an estimate "
            "based on live meteorological data and does not replace an official meteorological warning.",
            note_style,
        )
    )

    doc.build(story)
    return file_path