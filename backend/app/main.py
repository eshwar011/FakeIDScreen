"""
FastAPI Backend for AI-Based Fake Identity & Document Screening System.
Zero login friction — open the app, drop a file, get one crystal-clear verdict.
"""
from __future__ import annotations

import hashlib
import re
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.database import ARTIFACTS_DIR, UPLOADS_DIR, get_db, init_db
from app.face_matcher import compare_faces
from app.models import ScreeningRecord
from app.ocr_engine import is_ocr_ready
from app.pdf_report import build_pdf_report
from app.screener import screen_single_file

ALLOWED_EXT = {".pdf", ".docx", ".jpg", ".jpeg", ".png"}
IMG_EXT = {".jpg", ".jpeg", ".png"}
MAX_BYTES = 20 * 1024 * 1024


def _safe_name(name: str) -> str:
    base = Path(name or "file").name
    return re.sub(r"[^\w\s.\-()]", "_", base)[:160] or "file"


def _save_file(upload: UploadFile, record_id: str, suffix_tag: str = "", allowed: set = ALLOWED_EXT):
    orig = _safe_name(upload.filename or "upload")
    ext = Path(orig).suffix.lower()
    if ext not in allowed:
        raise HTTPException(400, f"Unsupported format '{ext}'. Allowed: {', '.join(sorted(allowed)).upper()}")
    data = upload.file.read(MAX_BYTES + 1)
    if len(data) == 0:
        raise HTTPException(400, "Uploaded file is empty.")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File exceeds 20 MB limit.")

    # Basic signature sanity check
    if ext == ".pdf" and not data[:5].startswith(b"%PDF-"):
        raise HTTPException(400, "Invalid PDF file signature.")
    if ext in (".jpg", ".jpeg") and not data[:3].startswith(b"\xff\xd8\xff"):
        raise HTTPException(400, "Invalid JPEG image signature.")
    if ext == ".png" and not data[:8].startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(400, "Invalid PNG image signature.")

    stored = f"{record_id}{suffix_tag}{ext}"
    out_path = UPLOADS_DIR / stored
    out_path.write_bytes(data)
    sha = hashlib.sha256(data).hexdigest()
    return orig, stored, out_path, len(data), sha, upload.content_type or "application/octet-stream"


def _serialize(r: ScreeningRecord) -> Dict[str, Any]:
    return {
        "id": r.id,
        "mode": r.mode,
        "title": r.title,
        "secondary_title": r.secondary_title,
        "file_size_bytes": r.file_size_bytes,
        "sha256_hash": r.sha256_hash,
        "mime_type": r.mime_type,
        "verdict": r.verdict,
        "headline": r.headline,
        "summary": r.summary,
        "trust_score": r.trust_score,
        "checks_passed": r.checks_passed,
        "checks_total": r.checks_total,
        "official_status": r.official_status,
        "checks": r.checks or [],
        "extracted": r.extracted or {},
        "regions": r.regions or [],
        "artifacts": r.artifacts or {},
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="AI-Based Fake Identity & Document Screening System", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok", "ocr_ready": is_ocr_ready()}


@app.post("/api/screen")
def screen_document(
    file: UploadFile = File(...),
    mode: str = Form("document"),
    db: Session = Depends(get_db),
):
    if mode not in ("document", "academic", "image"):
        mode = "document"
    rec_id = str(uuid.uuid4())
    orig, stored, path, size_b, sha, mime = _save_file(file, rec_id)
    res = screen_single_file(path, orig, mode, rec_id, ARTIFACTS_DIR)
    arts = dict(res["artifacts"])
    arts["original"] = stored

    rec = ScreeningRecord(
        id=rec_id,
        mode=mode,
        title=orig,
        file_size_bytes=size_b,
        sha256_hash=sha,
        mime_type=mime,
        verdict=res["verdict"],
        headline=res["headline"],
        summary=res["summary"],
        trust_score=res["trust_score"],
        checks_passed=res["checks_passed"],
        checks_total=res["checks_total"],
        official_status=res["official_status"],
        checks=res["checks"],
        extracted=res["extracted"],
        regions=res["regions"],
        artifacts=arts,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return _serialize(rec)


@app.post("/api/face-match")
def face_match(
    id_photo: UploadFile = File(...),
    selfie: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    rec_id = str(uuid.uuid4())
    o1, s1, p1, sz1, sha1, _ = _save_file(id_photo, rec_id, "_id", allowed=IMG_EXT)
    o2, s2, p2, sz2, _, _ = _save_file(selfie, rec_id, "_selfie", allowed=IMG_EXT)

    res = compare_faces(p1, p2, ARTIFACTS_DIR, rec_id)
    arts = dict(res["artifacts"])
    arts["original"] = s1
    arts["secondary"] = s2

    passed = sum(1 for c in res["checks"] if c["status"] == "PASS")
    total = sum(1 for c in res["checks"] if c["status"] in ("PASS", "WARN", "FAIL"))

    rec = ScreeningRecord(
        id=rec_id,
        mode="face_match",
        title=o1,
        secondary_title=o2,
        file_size_bytes=sz1 + sz2,
        sha256_hash=sha1,
        mime_type="image/pair",
        verdict=res["verdict"],
        headline=res["headline"],
        summary=res["summary"],
        trust_score=res["trust_score"],
        checks_passed=passed,
        checks_total=total,
        official_status="Local Computer-Vision Match Only — Not KYC Biometrics",
        checks=res["checks"],
        extracted=res["extracted"],
        regions=[],
        artifacts=arts,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return _serialize(rec)


@app.get("/api/history")
def list_history(db: Session = Depends(get_db)):
    rows = db.query(ScreeningRecord).order_by(ScreeningRecord.created_at.desc()).limit(100).all()
    return [_serialize(r) for r in rows]


@app.get("/api/history/{record_id}")
def get_history_item(record_id: str, db: Session = Depends(get_db)):
    rec = db.query(ScreeningRecord).filter(ScreeningRecord.id == record_id).first()
    if not rec:
        raise HTTPException(404, "Screening record not found.")
    return _serialize(rec)


@app.get("/api/history/{record_id}/artifact/{key}")
def get_artifact(record_id: str, key: str, db: Session = Depends(get_db)):
    rec = db.query(ScreeningRecord).filter(ScreeningRecord.id == record_id).first()
    if not rec:
        raise HTTPException(404, "Record not found.")
    fname = (rec.artifacts or {}).get(key)
    if not fname:
        raise HTTPException(404, "Artifact unavailable.")
    base_dir = UPLOADS_DIR if key in ("original", "secondary") else ARTIFACTS_DIR
    target = (base_dir / Path(fname).name).resolve()
    if base_dir.resolve() not in target.parents or not target.exists():
        raise HTTPException(404, "File missing.")
    return FileResponse(target)


@app.get("/api/history/{record_id}/report.pdf")
def download_pdf(record_id: str, db: Session = Depends(get_db)):
    rec = db.query(ScreeningRecord).filter(ScreeningRecord.id == record_id).first()
    if not rec:
        raise HTTPException(404, "Record not found.")
    pdf_bytes = build_pdf_report(rec)
    safe = Path(rec.title).stem[:50].replace('"', "")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="Screening_Report_{safe}.pdf"'},
    )


@app.delete("/api/history/{record_id}")
def delete_item(record_id: str, db: Session = Depends(get_db)):
    rec = db.query(ScreeningRecord).filter(ScreeningRecord.id == record_id).first()
    if not rec:
        raise HTTPException(404, "Record not found.")
    for k, fname in (rec.artifacts or {}).items():
        if not fname:
            continue
        base_dir = UPLOADS_DIR if k in ("original", "secondary") else ARTIFACTS_DIR
        t = (base_dir / Path(fname).name).resolve()
        if base_dir.resolve() in t.parents and t.exists():
            t.unlink(missing_ok=True)
    db.delete(rec)
    db.commit()
    return {"message": "Deleted."}
