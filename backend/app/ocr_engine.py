"""
Built-in OCR Engine powered by RapidOCR (ONNX Runtime).
Works out-of-the-box after `pip install -r requirements.txt` on Windows, macOS, and Linux —
NO separate Tesseract installer needed!
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

_OCR_INSTANCE = None
_OCR_INIT_ERROR: Optional[str] = None


def _get_ocr():
    global _OCR_INSTANCE, _OCR_INIT_ERROR
    if _OCR_INSTANCE is not None:
        return _OCR_INSTANCE
    if _OCR_INIT_ERROR is not None:
        return None
    try:
        from rapidocr_onnxruntime import RapidOCR

        _OCR_INSTANCE = RapidOCR()
        return _OCR_INSTANCE
    except Exception as exc:
        _OCR_INIT_ERROR = str(exc)
        return None


def is_ocr_ready() -> bool:
    return _get_ocr() is not None


def run_ocr(image_path: Path) -> Dict[str, Any]:
    """Extract readable text lines and average confidence from an image."""
    engine = _get_ocr()
    if engine is None:
        return {
            "available": False,
            "engine": "unavailable",
            "text": "",
            "lines": [],
            "word_count": 0,
            "confidence": 0.0,
            "error": _OCR_INIT_ERROR or "RapidOCR not installed",
        }

    try:
        result, _ = engine(str(image_path))
        if not result:
            return {
                "available": True,
                "engine": "RapidOCR (ONNX)",
                "text": "",
                "lines": [],
                "word_count": 0,
                "confidence": 0.0,
            }
        lines = []
        confs = []
        for item in result:
            # RapidOCR item format: [bbox, text, score]
            if len(item) >= 3:
                txt = str(item[1]).strip()
                if txt:
                    lines.append(txt)
                    confs.append(float(item[2]))
        full_text = "\n".join(lines).strip()
        avg_conf = round((sum(confs) / len(confs)) * 100, 1) if confs else 0.0
        return {
            "available": True,
            "engine": "RapidOCR (ONNX)",
            "text": full_text,
            "lines": lines,
            "word_count": len(full_text.split()),
            "confidence": avg_conf,
        }
    except Exception as exc:
        return {
            "available": True,
            "engine": "RapidOCR (ONNX)",
            "text": "",
            "lines": [],
            "word_count": 0,
            "confidence": 0.0,
            "error": str(exc),
        }
