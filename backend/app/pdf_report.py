"""Minimalist Silver & Obsidian PDF Screening Report Generator (ReportLab)."""
from __future__ import annotations

import io
from datetime import timezone
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

VERDICT_COLORS = {
    "PASS": (colors.HexColor("#065F46"), colors.HexColor("#ECFDF5"), colors.HexColor("#6EE7B7")),
    "REVIEW": (colors.HexColor("#92400E"), colors.HexColor("#FFFBEB"), colors.HexColor("#FCD34D")),
    "FAIL": (colors.HexColor("#991B1B"), colors.HexColor("#FEF2F2"), colors.HexColor("#FCA5A5")),
    "INCOMPLETE": (colors.HexColor("#334155"), colors.HexColor("#F1F5F9"), colors.HexColor("#CBD5E1")),
}


def build_pdf_report(rec: Any) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=15 * mm, bottomMargin=15 * mm)
    st = getSampleStyleSheet()
    s_title = ParagraphStyle("T", parent=st["Normal"], fontName="Helvetica-Bold", fontSize=16, textColor=colors.HexColor("#0F1117"))
    s_sub = ParagraphStyle("S", parent=st["Normal"], fontName="Helvetica", fontSize=8.5, textColor=colors.HexColor("#525A6B"))
    s_h = ParagraphStyle("H", parent=st["Normal"], fontName="Helvetica-Bold", fontSize=10.5, textColor=colors.HexColor("#0F1117"), spaceBefore=10, spaceAfter=4)
    s_body = ParagraphStyle("B", parent=st["Normal"], fontName="Helvetica", fontSize=8.8, textColor=colors.HexColor("#1F2430"), leading=12)

    dt = rec.created_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if rec.created_at else "—"
    story = [
        Paragraph("AI-Based Fake Identity & Document Screening Report", s_title),
        Paragraph(f"File: {rec.title}  •  Mode: {rec.mode.replace('_', ' ').title()}  •  {dt}", s_sub),
        HRFlowable(width="100%", thickness=1, color=colors.HexColor("#D1D5DB"), spaceBefore=6, spaceAfter=10),
    ]

    fg, bg, br = VERDICT_COLORS.get(rec.verdict, VERDICT_COLORS["INCOMPLETE"])
    vbox = Table(
        [
            [
                Paragraph(f"<font color='{fg.hexval()}'><b>{rec.verdict}: {rec.headline}</b></font>", s_title),
                Paragraph(f"<font size='18' color='{fg.hexval()}'><b>{rec.trust_score}%</b></font><br/><font size='7'>Score</font>", ParagraphStyle("C", parent=s_body, alignment=2)),
            ],
            [Paragraph(rec.summary, s_body), ""],
        ],
        colWidths=[138 * mm, 40 * mm],
    )
    vbox.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("BOX", (0, 0), (-1, -1), 1, br),
        ("SPAN", (0, 1), (1, 1)),
        ("PADDING", (0, 0), (-1, -1), 9),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(vbox)
    story.append(Spacer(1, 8))

    # Clear Check-by-Check Table
    story.append(Paragraph("Verification Checklist", s_h))
    rows = [["Check", "Result", "Plain-English Finding"]]
    for ch in (rec.checks or []):
        rows.append([
            Paragraph(f"<b>{ch.get('name', '')}</b>", s_body),
            ch.get("status", "INFO"),
            Paragraph(str(ch.get("reason", "")), s_sub),
        ])
    tbl = Table(rows, colWidths=[50 * mm, 20 * mm, 108 * mm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F1117")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(tbl)

    # Extracted Fields (if any)
    clean_ext = {k: v for k, v in (rec.extracted or {}).items() if not k.startswith("_")}
    if clean_ext:
        story.append(Spacer(1, 6))
        story.append(Paragraph("Extracted Details", s_h))
        erows = [[str(k), Paragraph(str(v), s_sub)] for k, v in clean_ext.items()]
        etbl = Table(erows, colWidths=[54 * mm, 124 * mm])
        etbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(etbl)

    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#CBD5E1"), spaceAfter=5))
    story.append(Paragraph(
        "<b>Important Disclaimer:</b> This report reflects automated local forensic screening only. "
        "It does NOT confirm official issuance by any government agency or university. "
        f"Record ID: {rec.id}",
        s_sub,
    ))
    doc.build(story)
    return buf.getvalue()
