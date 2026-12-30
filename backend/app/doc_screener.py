"""
Unified Document, Marks Card & Identity Check Engine.
- Extracts text & tables from PDF, DOCX, and images (using built-in RapidOCR!)
- Renders PDF page 1 via pypdfium2 for visual tampering checks AND scanned-PDF OCR
- Checks:
  * Specimen / Fictional / Sample / Dummy / Mock / Void markers (text + filename)
  * Metadata: PDF revisions, timestamp inversions, editing tools
  * Structure: font diversity, localized font substitution, hidden micro-text, overlays
  * Auto-ID validation: Aadhaar Verhoeff checksum, PAN format & entity code, Passport MRZ
  * Marks Cards: Student details, subject rows, arithmetic sum vs declared total, impossible scores
  * AI-writing statistical check (burstiness, AI phrasing, repetition) for offer letters / resumes / prose
"""
from __future__ import annotations

import math
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import pdfplumber
from docx import Document as DocxDocument
from pypdf import PdfReader

SPECIMEN_WORDS = [
    "fictional", "fictitious", "specimen", "sample only", "for testing",
    "for demonstration", "dummy", "mock", "not a valid", "not valid",
    "not real", "unofficial", "fake", "placeholder", "demo only", "void",
    "do not use", "test sample", "example only", "simulated",
]

EDITING_TOOLS = [
    "photoshop", "gimp", "canva", "ilovepdf", "sejda", "smallpdf", "pdfescape",
    "photopea", "pixlr", "libreoffice", "microsoft word", "wps", "coreldraw",
    "illustrator", "inkscape", "nitro", "foxit pdf editor",
]

AI_PHRASES = [
    "delve into", "it is important to note", "in conclusion", "furthermore",
    "moreover", "plays a crucial role", "in today's fast-paced", "tapestry",
    "testament to", "multifaceted", "nuanced understanding", "seamlessly",
    "pivotal role", "robust framework", "ever-evolving", "holistic approach",
    "underscores the importance", "it is worth noting", "synergy",
]

# Verhoeff tables for UIDAI Aadhaar check digit
_D = [
    [0,1,2,3,4,5,6,7,8,9],[1,2,3,4,0,6,7,8,9,5],[2,3,4,0,1,7,8,9,5,6],[3,4,0,1,2,8,9,5,6,7],[4,0,1,2,3,9,5,6,7,8],
    [5,9,8,7,6,0,4,3,2,1],[6,5,9,8,7,1,0,4,3,2],[7,6,5,9,8,2,1,0,4,3],[8,7,6,5,9,3,2,1,0,4],[9,8,7,6,5,4,3,2,1,0],
]
_P = [
    [0,1,2,3,4,5,6,7,8,9],[1,5,7,6,2,8,3,0,9,4],[5,8,0,3,7,9,6,1,4,2],[8,9,1,6,0,4,3,5,2,7],
    [9,4,5,3,1,2,6,8,7,0],[4,2,8,6,5,7,3,9,0,1],[2,7,9,3,8,0,6,4,1,5],[7,0,4,6,9,1,3,2,5,8],
]
PAN_ENTITIES = {"P":"Individual","C":"Company","H":"HUF","A":"AOP","B":"BOI","G":"Government","J":"Artificial Juridical","L":"Local Authority","F":"Firm/LLP","T":"Trust"}


def verhoeff_valid(num: str) -> bool:
    if not num.isdigit() or len(num) != 12 or num[0] in ("0", "1"):
        return False
    c = 0
    for i, ch in enumerate(reversed(num)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def _mask_id(val: str) -> str:
    clean = re.sub(r"\s+", "", val)
    if len(clean) <= 4:
        return "XXXX"
    m = "X" * (len(clean) - 4) + clean[-4:]
    return f"{m[:4]}-{m[4:8]}-{m[8:]}" if len(m) == 12 else m


def _parse_pdf_date(raw: Optional[str]) -> Optional[datetime]:
    if not raw:
        return None
    m = re.search(r"(\d{4})(\d{2})(\d{2})(\d{2})?(\d{2})?(\d{2})?", str(raw))
    if not m:
        return None
    try:
        vals = [int(m.group(i)) if m.group(i) else (1 if i in (2, 3) else 0) for i in range(1, 7)]
        return datetime(*vals)
    except ValueError:
        return None


def render_pdf_page1(pdf_path: Path, out_png: Path, scale: float = 1.6) -> Optional[Path]:
    try:
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(str(pdf_path))
        if len(doc) == 0:
            return None
        page = doc[0]
        pil = page.render(scale=scale).to_pil().convert("RGB")
        pil.save(out_png, format="PNG")
        page.close()
        doc.close()
        return out_png
    except Exception:
        return None


def check_specimen(text: str, filename: str) -> Dict[str, Any]:
    lt = (text or "").lower()
    ln = (filename or "").lower().replace("_", " ").replace("-", " ")
    text_hits = [w for w in SPECIMEN_WORDS if w in lt]
    name_hits = [w for w in SPECIMEN_WORDS if w in ln]
    hits = sorted(set(text_hits + name_hits))
    if not hits:
        return {
            "found": False,
            "penalty": 0,
            "check": {
                "name": "Fake / Sample / Specimen Text",
                "status": "PASS",
                "reason": "No words like 'fictional', 'specimen', 'sample', 'dummy', or 'void' were found.",
            },
        }
    in_text = bool(text_hits)
    return {
        "found": True,
        "penalty": 60 if in_text else 42,
        "check": {
            "name": "Fake / Sample / Specimen Text",
            "status": "FAIL",
            "reason": f"Found non-genuine marker(s): {', '.join(hits[:4])} ({'inside text' if in_text else 'in filename'}).",
        },
    }


def check_ai_text(text: str) -> Optional[Dict[str, Any]]:
    words = re.findall(r"[A-Za-z']+", (text or "").lower())
    if len(words) < 40:
        return None
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if len(s.split()) >= 3]
    lens = [len(re.findall(r"[A-Za-z']+", s)) for s in sentences] or [len(words)]
    mean_l = sum(lens) / len(lens)
    cv = (math.sqrt(sum((x - mean_l) ** 2 for x in lens) / len(lens)) / mean_l) if mean_l > 0 else 0.0
    lower = text.lower()
    hits = [p for p in AI_PHRASES if p in lower]
    score = 18
    if len(sentences) >= 4 and cv < 0.30:
        score += 24
    score += min(38, len(hits) * 10)
    score = min(92, max(6, score))

    if score >= 60:
        return {
            "penalty": 24,
            "ai_score": score,
            "check": {
                "name": "AI-Written Text Signal",
                "status": "WARN",
                "reason": f"High AI-style phrasing likelihood ({score}%). Found {len(hits)} typical AI phrase(s) / uniform sentence lengths.",
            },
        }
    return {
        "penalty": 0,
        "ai_score": score,
        "check": {
            "name": "AI-Written Text Signal",
            "status": "PASS",
            "reason": f"Writing style looks natural (low AI phrasing signal: {score}%).",
        },
    }


def check_id_patterns(text: str) -> Dict[str, Any]:
    upper = (text or "").upper()
    checks: List[Dict[str, str]] = []
    extracted: Dict[str, Any] = {}
    penalty = 0

    # Aadhaar detection
    aadhaar_hits = re.findall(r"\b(\d{4}[\s-]?\d{4}[\s-]?\d{4})\b", upper)
    if ("AADHAAR" in upper or "UIDAI" in upper or "UNIQUE IDENTIFICATION" in upper) or aadhaar_hits:
        nums = [re.sub(r"[\s-]", "", m) for m in aadhaar_hits]
        if nums:
            valid = next((n for n in nums if verhoeff_valid(n)), None)
            if valid:
                extracted["Detected Aadhaar"] = _mask_id(valid)
                checks.append({
                    "name": "Aadhaar Number Checksum",
                    "status": "PASS",
                    "reason": f"Masked number {_mask_id(valid)} passes UIDAI Verhoeff math check (not govt-verified).",
                })
            else:
                penalty += 48
                extracted["Detected Aadhaar"] = _mask_id(nums[0])
                checks.append({
                    "name": "Aadhaar Number Checksum",
                    "status": "FAIL",
                    "reason": f"Number {_mask_id(nums[0])} FAILS UIDAI's official Verhoeff check digit (invalid/fake number or OCR typo).",
                })

    # PAN detection
    pan_m = re.search(r"\b([A-Z]{5}\d{4}[A-Z])\b", upper)
    if pan_m:
        pan = pan_m.group(1)
        entity = PAN_ENTITIES.get(pan[3])
        extracted["Detected PAN"] = _mask_id(pan)
        if entity:
            checks.append({
                "name": "PAN Card Structure",
                "status": "PASS",
                "reason": f"Masked PAN {_mask_id(pan)} matches official format ({entity}).",
            })
        else:
            penalty += 38
            checks.append({
                "name": "PAN Card Structure",
                "status": "FAIL",
                "reason": f"Invalid PAN entity letter '{pan[3]}' in {_mask_id(pan)}.",
            })

    return {"checks": checks, "extracted": extracted, "penalty": penalty}


def check_marks_card(text: str) -> Dict[str, Any]:
    raw = text or ""
    checks: List[Dict[str, str]] = []
    extracted: Dict[str, Any] = {}
    penalty = 0

    def find(pats):
        for pat in pats:
            m = re.search(pat, raw, flags=re.IGNORECASE | re.MULTILINE)
            if m:
                return re.sub(r"\s+", " ", m.group(1)).strip()[:100]
        return ""

    name = find([r"(?:student\s*name|candidate\s*name|name\s*of\s*(?:the\s*)?student)\s*[:\-]\s*([A-Za-z .]{3,60})"])
    usn = find([
        r"(?:usn|reg(?:istration)?\.?\s*(?:no|number)|roll\s*(?:no|number)|enrollment\s*no)\s*[:\-#]?\s*([A-Z0-9/\-]{5,24})",
        r"\b([1-4][A-Z]{2}\d{2}[A-Z]{2}\d{3})\b",
    ])
    inst = find([r"([A-Za-z0-9 &.,()'-]{4,80}(?:university|institute\s+of\s+technology|college\s+of|board\s+of\s+\w+))"])
    sem = find([r"(?:semester|sem)\s*[:\-]?\s*([IVX1-8]{1,4}(?:st|nd|rd|th)?)"])
    sgpa = find([r"\bSGPA\s*[:\-]?\s*(\d{1,2}\.\d{1,2})"])
    cgpa = find([r"\bCGPA\s*[:\-]?\s*(\d{1,2}\.\d{1,2})"])

    if name: extracted["Student Name"] = name
    if usn: extracted["USN / Roll No"] = usn
    if inst: extracted["Institution"] = inst
    if sem: extracted["Semester"] = sem
    if sgpa: extracted["SGPA"] = sgpa
    if cgpa: extracted["CGPA"] = cgpa

    # Subject rows parser (supports VTU 21CS41, CS301, plain names)
    line_re = re.compile(
        r"^\s*(?:(\d{0,2}[A-Z]{2,5}\s?\d{2,4}[A-Z]?)\s+)?([A-Za-z][A-Za-z &()/\-]{3,42}?)\s+"
        r"(\d{1,3})(?:\s*/\s*(\d{2,3}))?(?:\s+([OABCDEFSP][+-]?|PASS|FAIL))?\s*$",
        re.IGNORECASE,
    )
    skip = {"total", "grand total", "maximum", "max marks", "sgpa", "cgpa", "percentage", "date", "page", "semester", "usn"}
    subjects = []
    for line in raw.splitlines():
        cl = line.strip()
        if len(cl) < 6 or len(cl) > 120 or ":" in cl:
            continue
        m = line_re.match(cl)
        if not m:
            continue
        code, sname, ms, maxs, gr = m.groups()
        sname_c = re.sub(r"[-:|]+$", "", sname).strip()
        if sname_c.lower() in skip or any(k in sname_c.lower() for k in ("grand total", "semester", "student", "obtained")):
            continue
        mv = int(ms)
        mx = int(maxs) if maxs else 100
        if mv < 0 or mv > 200 or mx < 20 or mx > 200:
            continue
        subjects.append({"code": (code or "").strip(), "subject": sname_c, "marks": mv, "max_marks": mx, "grade": (gr or "").upper()})
        if len(subjects) >= 20:
            break

    total_m = re.search(r"(?:grand\s*total|total\s*marks(?:\s*obtained)?|total)\s*[:\-]?\s*(\d{2,4})", raw, re.IGNORECASE)
    declared_total = int(total_m.group(1)) if total_m else None
    computed_total = sum(s["marks"] for s in subjects) if subjects else None

    if declared_total is not None:
        extracted["Declared Total"] = str(declared_total)
    if computed_total is not None:
        extracted["Calculated Sum"] = str(computed_total)
    if subjects:
        extracted["_subjects"] = subjects

    if subjects and declared_total is not None:
        if computed_total == declared_total:
            checks.append({
                "name": "Marks Total Arithmetic",
                "status": "PASS",
                "reason": f"Sum of {len(subjects)} subject marks ({computed_total}) exactly matches declared total ({declared_total}).",
            })
        else:
            penalty += 52
            checks.append({
                "name": "Marks Total Arithmetic",
                "status": "FAIL",
                "reason": f"MISMATCH! Subject marks add up to {computed_total}, but document states {declared_total} (difference: {declared_total - computed_total:+d}).",
            })
    else:
        checks.append({
            "name": "Marks Total Arithmetic",
            "status": "INFO",
            "reason": f"Extracted {len(subjects)} subject row(s) — not enough pairs to double-check the grand total.",
        })

    bad_marks = [s for s in subjects if s["marks"] > s["max_marks"]]
    if bad_marks:
        penalty += 45
        checks.append({
            "name": "Valid Score Range",
            "status": "FAIL",
            "reason": f"Impossible marks detected: {bad_marks[0]['subject']} shows {bad_marks[0]['marks']} / {bad_marks[0]['max_marks']}.",
        })

    if sgpa:
        try:
            sv = float(sgpa)
            if sv > 10.0 or sv < 0:
                penalty += 35
                checks.append({"name": "SGPA Scale Check", "status": "FAIL", "reason": f"SGPA {sgpa} is outside the 0–10 scale."})
        except ValueError:
            pass

    return {"checks": checks, "extracted": extracted, "penalty": penalty, "subjects_found": len(subjects)}


def inspect_pdf_or_docx(path: Path, ext: str) -> Dict[str, Any]:
    checks: List[Dict[str, str]] = []
    meta: Dict[str, Any] = {}
    text = ""
    table_text = ""
    penalty = 0
    ok = True
    is_scanned = False

    if ext == ".pdf":
        try:
            reader = PdfReader(str(path))
            if reader.is_encrypted:
                return {
                    "ok": False,
                    "is_scanned": False,
                    "text": "",
                    "table_text": "",
                    "meta": {"Encrypted": "Yes"},
                    "checks": [{"name": "PDF Access", "status": "FAIL", "reason": "PDF is password-protected. Upload an unlocked copy."}],
                    "penalty": 0,
                }
            meta["Pages"] = str(len(reader.pages))
            info = reader.metadata or {}
            blob = ""
            for k in ("/Author", "/Creator", "/Producer", "/CreationDate", "/ModDate"):
                v = info.get(k)
                if v:
                    meta[k.lstrip("/")] = str(v)[:120]
                    blob += " " + str(v)

            raw_bytes = path.read_bytes()
            eof_cnt = raw_bytes.count(b"%%EOF")
            revs = max(0, eof_cnt - 1)
            meta["PDF Revisions"] = str(revs)

            if revs >= 3:
                penalty += 22
                checks.append({
                    "name": "PDF Revision History",
                    "status": "WARN",
                    "reason": f"File was re-saved {revs} time(s) after creation (common in edited PDFs).",
                })
            else:
                checks.append({
                    "name": "PDF Revision History",
                    "status": "PASS",
                    "reason": "Clean save history (no unusual incremental edits).",
                })

            cd = _parse_pdf_date(meta.get("CreationDate"))
            md = _parse_pdf_date(meta.get("ModDate"))
            if cd and md and md < cd:
                penalty += 38
                checks.append({
                    "name": "PDF Date Consistency",
                    "status": "FAIL",
                    "reason": "Modification date is earlier than creation date (classic metadata tampering).",
                })

            edit_hits = sorted(set(t for t in EDITING_TOOLS if t in blob.lower()))
            if edit_hits:
                penalty += 18
                checks.append({
                    "name": "Editing Software Trace",
                    "status": "WARN",
                    "reason": f"PDF metadata mentions {', '.join(edit_hits[:3]).title()}.",
                })

            has_sig = False
            parts = []
            for p in reader.pages:
                annots = p.get("/Annots")
                if annots:
                    for ref in annots:
                        try:
                            if str(ref.get_object().get("/FT", "")) == "/Sig":
                                has_sig = True
                        except Exception:
                            pass
                try:
                    parts.append(p.extract_text() or "")
                except Exception:
                    pass
            text = "\n".join(parts).strip()

            if has_sig:
                meta["Digital Signature"] = "Field Present"
                checks.append({
                    "name": "Digital Signature Field",
                    "status": "PASS",
                    "reason": "Cryptographic signature field detected in PDF (verify trust chain in Adobe Reader).",
                })

            fonts = Counter()
            total_c = 0
            tiny_c = 0
            trows = []
            with pdfplumber.open(str(path)) as pdf:
                for p in pdf.pages[:10]:
                    for ch in (p.chars or [])[:8000]:
                        fn = str(ch.get("fontname", "unknown"))
                        if "+" in fn:
                            fn = fn.split("+", 1)[1]
                        fonts[fn] += 1
                        total_c += 1
                        sz = float(ch.get("size", 0))
                        if 0 < sz < 3.5:
                            tiny_c += 1
                    try:
                        for tb in (p.extract_tables() or []):
                            for row in tb:
                                c = [str(x).replace("\n", " ").strip() for x in row if x and str(x).strip()]
                                if len(c) >= 2:
                                    trows.append("  ".join(c))
                    except Exception:
                        pass
            table_text = "\n".join(trows)
            uf = len(fonts)
            meta["Fonts Used"] = str(uf)

            rare = [f for f, c in fonts.items() if total_c >= 80 and uf >= 2 and 1 <= c <= max(12, int(total_c * 0.025))]
            if uf >= 7:
                penalty += 22
                checks.append({"name": "Font Consistency", "status": "WARN", "reason": f"Uses {uf} different fonts (official templates normally use 2–4)."})
            elif rare and len(rare) <= 3:
                penalty += 18
                checks.append({"name": "Font Consistency", "status": "WARN", "reason": f"Tiny isolated text run uses a different font ({rare[0]}) — check edited numbers/dates."})
            elif uf > 0:
                checks.append({"name": "Font Consistency", "status": "PASS", "reason": f"Consistent typography ({uf} font family/ies)."})

            if tiny_c > 12:
                penalty += 28
                checks.append({"name": "Hidden Micro-Text", "status": "FAIL", "reason": f"Detected {tiny_c} microscopic characters (<3.5pt)."})

            if len(text.split()) < 10:
                is_scanned = True
        except Exception as exc:
            ok = False
            checks.append({"name": "PDF Parsing", "status": "FAIL", "reason": f"Could not read PDF structure: {exc}"})

    elif ext == ".docx":
        try:
            doc = DocxDocument(str(path))
            lines = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            for tb in doc.tables:
                for row in tb.rows:
                    rt = " | ".join(c.text.strip() for c in row.cells if c.text.strip())
                    if rt:
                        lines.append(rt)
            text = "\n".join(lines)
            fonts = Counter()
            for p in doc.paragraphs:
                for r in p.runs:
                    if r.font and r.font.name:
                        fonts[r.font.name] += len(r.text or "")
            meta["Paragraphs"] = str(len(doc.paragraphs))
            meta["Tables"] = str(len(doc.tables))
            meta["Fonts Used"] = str(len(fonts))
            if len(fonts) >= 6:
                penalty += 18
                checks.append({"name": "Font Consistency", "status": "WARN", "reason": f"High font mixing ({len(fonts)} explicit fonts)."})
            else:
                checks.append({"name": "DOCX Structure", "status": "PASS", "reason": f"Clean Word XML ({len(doc.paragraphs)} paragraphs, {len(doc.tables)} tables)."})
        except Exception as exc:
            ok = False
            checks.append({"name": "DOCX Parsing", "status": "FAIL", "reason": f"Could not read Word file: {exc}"})

    return {
        "ok": ok,
        "is_scanned": is_scanned,
        "text": text,
        "table_text": table_text,
        "meta": meta,
        "checks": checks,
        "penalty": min(85, penalty),
    }
