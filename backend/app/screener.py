"""
Master Screening Orchestrator.
Produces one unmistakable, zero-confusion verdict:
- PASS       : No obvious signs of fake/tampering found
- REVIEW     : Suspicious indicators found — manual check advised
- FAIL       : Strong signs of fake, specimen, or altered content
- INCOMPLETE : Could not extract enough readable info
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from app.doc_screener import (
    check_ai_text,
    check_id_patterns,
    check_marks_card,
    check_specimen,
    inspect_pdf_or_docx,
    render_pdf_page1,
)
from app.forensics import analyze_image
from app.ocr_engine import run_ocr


def screen_single_file(
    file_path: Path,
    original_filename: str,
    mode: str,
    record_id: str,
    artifacts_dir: Path,
) -> Dict[str, Any]:
    ext = file_path.suffix.lower()
    checks: List[Dict[str, str]] = []
    extracted: Dict[str, Any] = {}
    artifacts: Dict[str, str] = {}
    regions: List[Dict[str, Any]] = []
    penalty = 0
    text = ""
    table_text = ""
    readable = True

    # ---- Mode: AI Image & Edit Check OR image file ----
    if ext in (".jpg", ".jpeg", ".png"):
        img_res = analyze_image(file_path, artifacts_dir, record_id)
        readable = img_res["ok"]
        checks.extend(img_res["checks"])
        regions = img_res["regions"]
        penalty += img_res["penalties"]
        if img_res["ela_name"]:
            artifacts["ela"] = img_res["ela_name"]
        if img_res["noise_name"]:
            artifacts["noise"] = img_res["noise_name"]
        for k, v in img_res["metrics"].items():
            extracted[k.replace("_", " ").title()] = str(v)

        # Always run built-in RapidOCR on documents/marks cards/images!
        if mode in ("academic", "document") or True:
            ocr = run_ocr(file_path)
            if ocr["available"] and ocr["word_count"] > 0:
                text = ocr["text"]
                extracted["OCR Engine"] = f"RapidOCR ({ocr['word_count']} words, {ocr['confidence']}% conf)"
                checks.append({
                    "name": "Built-in OCR Text Read",
                    "status": "PASS",
                    "reason": f"Read {ocr['word_count']} words automatically using RapidOCR.",
                })
            elif mode in ("academic", "document"):
                checks.append({
                    "name": "Built-in OCR Text Read",
                    "status": "INFO",
                    "reason": "Little or no printed text detected in this image.",
                })

    elif ext in (".pdf", ".docx"):
        doc = inspect_pdf_or_docx(file_path, ext)
        readable = doc["ok"]
        checks.extend(doc["checks"])
        penalty += doc["penalty"]
        text = doc["text"]
        table_text = doc["table_text"]
        for k, v in doc["meta"].items():
            extracted[k] = str(v)

        if ext == ".pdf" and doc["ok"]:
            p1_path = artifacts_dir / f"{record_id}_page1.png"
            rendered = render_pdf_page1(file_path, p1_path)
            if rendered and rendered.exists():
                artifacts["page1"] = p1_path.name
                # If scanned PDF has little text, run built-in RapidOCR automatically!
                if doc["is_scanned"] or len(text.split()) < 12:
                    ocr = run_ocr(rendered)
                    if ocr["available"] and ocr["word_count"] > 0:
                        text = ocr["text"]
                        extracted["OCR Engine"] = f"RapidOCR on PDF page 1 ({ocr['word_count']} words)"
                        checks.append({
                            "name": "Scanned PDF OCR",
                            "status": "PASS",
                            "reason": f"Scanned PDF read automatically via RapidOCR ({ocr['word_count']} words, {ocr['confidence']}% conf).",
                        })
                    else:
                        checks.append({
                            "name": "Scanned PDF OCR",
                            "status": "WARN",
                            "reason": "PDF appears image-only and RapidOCR could not read clear text.",
                        })
                # Run light visual ELA/noise check on rendered page 1
                vis = analyze_image(rendered, artifacts_dir, record_id)
                if vis["ok"]:
                    if vis["ela_name"]:
                        artifacts["ela"] = vis["ela_name"]
                    if vis["noise_name"]:
                        artifacts["noise"] = vis["noise_name"]
    else:
        readable = False
        checks.append({
            "name": "File Format",
            "status": "FAIL",
            "reason": f"Unsupported file format '{ext}'. Upload PDF, DOCX, JPG, or PNG.",
        })

    # ---- Specimen / Fictional / Sample Screening (ALL modes) ----
    spec = check_specimen(text, original_filename)
    checks.append(spec["check"])
    penalty += spec["penalty"]

    # ---- Auto ID checksums (if Aadhaar or PAN appears anywhere!) ----
    id_res = check_id_patterns(text)
    if id_res["checks"]:
        checks.extend(id_res["checks"])
        extracted.update(id_res["extracted"])
        penalty += id_res["penalty"]

    # ---- Academic Marks Card check ----
    combined_txt = f"{text}\n{table_text}".strip()
    is_marks = mode == "academic" or sum(1 for kw in ("sgpa", "cgpa", "usn", "marks", "semester", "grand total") if kw in combined_txt.lower()) >= 2
    if is_marks:
        mres = check_marks_card(combined_txt)
        checks.extend(mres["checks"])
        extracted.update(mres["extracted"])
        penalty += mres["penalty"]

    # ---- AI-written prose check (for documents / offer letters / resumes) ----
    if mode == "document" and len(text.split()) >= 40:
        ai_res = check_ai_text(text)
        if ai_res:
            checks.append(ai_res["check"])
            extracted["AI Text Signal"] = f"{ai_res['ai_score']}%"
            penalty += ai_res["penalty"]

    # ---- Clear, Honest, Zero-Confusion Verdict ----
    fail_count = sum(1 for c in checks if c["status"] == "FAIL")
    warn_count = sum(1 for c in checks if c["status"] == "WARN")
    pass_count = sum(1 for c in checks if c["status"] == "PASS")
    scorable_total = sum(1 for c in checks if c["status"] in ("PASS", "WARN", "FAIL"))

    trust_score = int(round(max(4, min(96, 94 - penalty))))

    if not readable:
        verdict = "INCOMPLETE"
        headline = "Could Not Read This File"
        summary = "The file could not be decoded or is password-protected. Please upload an unlocked PDF, DOCX, JPG, or PNG."
        trust_score = 0
    elif fail_count >= 1 and (spec["found"] or penalty >= 42 or fail_count >= 2):
        verdict = "FAIL"
        headline = "Strong Signs of Fake / Altered Content"
        first_fail = next(c["reason"] for c in checks if c["status"] == "FAIL")
        summary = f"{fail_count} check(s) failed. Main issue: {first_fail}"
    elif fail_count == 1 or warn_count >= 1 or penalty >= 18:
        verdict = "REVIEW"
        headline = "Needs Manual Check"
        first_issue = next((c["reason"] for c in checks if c["status"] in ("FAIL", "WARN")), "Minor anomalies detected.")
        summary = f"{fail_count} failed and {warn_count} warning(s). Check: {first_issue}"
    else:
        verdict = "PASS"
        headline = "No Obvious Tampering Found"
        summary = (
            f"All {pass_count} completed forensic checks passed with no clear signs of editing or fake markers. "
            "Always confirm official documents directly with the issuing authority."
        )

    return {
        "verdict": verdict,
        "headline": headline,
        "summary": summary,
        "trust_score": trust_score,
        "checks_passed": pass_count,
        "checks_total": scorable_total,
        "official_status": "Local Forensic Screening Only — Not Officially Verified",
        "checks": checks,
        "extracted": extracted,
        "regions": regions,
        "artifacts": artifacts,
    }
