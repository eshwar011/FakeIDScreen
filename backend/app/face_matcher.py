"""
ID Photo vs. Selfie Face Matching Service (OpenCV).
- Detects the primary face in both images using OpenCV's bundled Haar cascade.
- Draws clean bounding boxes on preview PNGs and saves cropped face thumbnails.
- Computes a deterministic multi-metric similarity score combining:
  * HOG (Histogram of Oriented Gradients) shape cosine similarity
  * Multi-region normalized grayscale structural correlation
  * Local Binary Pattern (LBP) micro-texture histogram similarity
  * Illumination-normalized LAB color histogram (a/b skin/tone distribution)
NOTE: Lightweight local computer-vision comparison — NOT a forensic biometric / KYC guarantee.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np


def _detect_largest_face(img_bgr: np.ndarray) -> Tuple[Optional[Tuple[int, int, int, int]], int]:
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    detector = cv2.CascadeClassifier(cascade_path)
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    faces = detector.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(48, 48),
    )
    if len(faces) == 0:
        # Retry slightly more relaxed for small ID card portraits
        faces = detector.detectMultiScale(gray, scaleFactor=1.08, minNeighbors=3, minSize=(32, 32))
    if len(faces) == 0:
        return None, 0
    best = max(faces, key=lambda b: b[2] * b[3])
    return tuple(int(v) for v in best), len(faces)


def _crop_and_annotate(img_bgr: np.ndarray, box: Tuple[int, int, int, int], color: Tuple[int, int, int], out_path: Path) -> np.ndarray:
    h, w = img_bgr.shape[:2]
    x, y, bw, bh = box
    pad = int(0.18 * max(bw, bh))
    x0, y0 = max(0, x - pad), max(0, y - pad)
    x1, y1 = min(w, x + bw + pad), min(h, y + bh + pad)
    crop = img_bgr[y0:y1, x0:x1].copy()

    vis = img_bgr.copy()
    thick = max(2, int(max(w, h) / 220))
    cv2.rectangle(vis, (x, y), (x + bw, y + bh), color, thick)
    # Resize preview gently if huge
    if max(vis.shape[:2]) > 900:
        scale = 900 / max(vis.shape[:2])
        vis = cv2.resize(vis, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(out_path), vis)
    return cv2.resize(crop, (128, 128), interpolation=cv2.INTER_AREA)


def _hog_descriptor(gray_128: np.ndarray) -> np.ndarray:
    hog = cv2.HOGDescriptor((128, 128), (32, 32), (16, 16), (16, 16), 9)
    vec = hog.compute(gray_128).flatten().astype(np.float32)
    return vec / (np.linalg.norm(vec) + 1e-7)


def _lbp_hist(gray_128: np.ndarray) -> np.ndarray:
    g = gray_128.astype(np.int16)
    center = g[1:-1, 1:-1]
    code = np.zeros_like(center, dtype=np.uint8)
    offsets = [(-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1)]
    for bit, (dy, dx) in enumerate(offsets):
        nbr = g[1 + dy:g.shape[0] - 1 + dy, 1 + dx:g.shape[1] - 1 + dx]
        code |= ((nbr >= center).astype(np.uint8) << bit)
    # Split into 2x2 spatial grid for stronger identity preservation
    h, w = code.shape
    hists = []
    for r in (0, h // 2):
        for c in (0, w // 2):
            patch = code[r:r + h // 2, c:c + w // 2]
            hist, _ = np.histogram(patch, bins=32, range=(0, 256))
            hists.append(hist.astype(np.float32))
    vec = np.concatenate(hists)
    return vec / (np.linalg.norm(vec) + 1e-7)


def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.clip(np.dot(a, b) / ((np.linalg.norm(a) * np.linalg.norm(b)) + 1e-7), 0.0, 1.0))


def _prepare_gray(face_bgr: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2GRAY)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    return clahe.apply(gray)


def compare_faces(img1_path: Path, img2_path: Path, artifacts_dir: Path, record_id: str) -> Dict[str, Any]:
    checks: List[Dict[str, str]] = []
    img1 = cv2.imread(str(img1_path))
    img2 = cv2.imread(str(img2_path))

    if img1 is None or img2 is None:
        return {
            "verdict": "INCOMPLETE",
            "headline": "Could Not Open One or Both Images",
            "summary": "Upload two clear JPG or PNG photos containing visible faces.",
            "trust_score": 0,
            "checks": [{"name": "Image Decode", "status": "FAIL", "reason": "One or both uploaded files could not be decoded."}],
            "extracted": {},
            "artifacts": {},
        }

    box1, count1 = _detect_largest_face(img1)
    box2, count2 = _detect_largest_face(img2)

    if box1 is None or box2 is None:
        checks.append({
            "name": "Face Detection (ID / Reference)",
            "status": "PASS" if box1 else "FAIL",
            "reason": f"Detected {count1} face(s)." if box1 else "No clear front-facing face found. Use a sharper, well-lit image.",
        })
        checks.append({
            "name": "Face Detection (Selfie / Second)",
            "status": "PASS" if box2 else "FAIL",
            "reason": f"Detected {count2} face(s)." if box2 else "No clear front-facing face found. Remove sunglasses/glare and face the camera.",
        })
        return {
            "verdict": "INCOMPLETE",
            "headline": "Face Not Detected in One or Both Photos",
            "summary": "Both images need a clear, front-facing, well-lit face to compare them accurately.",
            "trust_score": 25,
            "checks": checks,
            "extracted": {"faces_in_photo_1": count1, "faces_in_photo_2": count2},
            "artifacts": {},
        }

    checks.append({
        "name": "Face Detection (ID / Reference)",
        "status": "PASS" if count1 == 1 else "WARN",
        "reason": "1 clear face located." if count1 == 1 else f"Found {count1} faces — comparing the largest face.",
    })
    checks.append({
        "name": "Face Detection (Selfie / Second)",
        "status": "PASS" if count2 == 1 else "WARN",
        "reason": "1 clear face located." if count2 == 1 else f"Found {count2} faces — comparing the largest face.",
    })

    # Compute raw descriptors BEFORE choosing final annotation color
    f1_raw = img1[box1[1]:box1[1] + box1[3], box1[0]:box1[0] + box1[2]]
    f2_raw = img2[box2[1]:box2[1] + box2[3], box2[0]:box2[0] + box2[2]]
    f1_128 = cv2.resize(f1_raw, (128, 128), interpolation=cv2.INTER_AREA)
    f2_128 = cv2.resize(f2_raw, (128, 128), interpolation=cv2.INTER_AREA)

    g1 = _prepare_gray(f1_128)
    g2 = _prepare_gray(f2_128)

    hog_sim = _cosine(_hog_descriptor(g1), _hog_descriptor(g2))
    lbp_sim = _cosine(_lbp_hist(g1), _lbp_hist(g2))

    # Normalized structural correlation
    g1n = (g1.astype(np.float32) - g1.mean()) / (g1.std() + 1e-5)
    g2n = (g2.astype(np.float32) - g2.mean()) / (g2.std() + 1e-5)
    corr_raw = float(np.mean(g1n * g2n))
    corr_sim = float(np.clip((corr_raw + 0.1) / 1.1, 0.0, 1.0))

    # LAB chroma similarity (illumination-tolerant skin/tone cue)
    lab1 = cv2.cvtColor(f1_128, cv2.COLOR_BGR2LAB)
    lab2 = cv2.cvtColor(f2_128, cv2.COLOR_BGR2LAB)
    h1 = cv2.calcHist([lab1], [1, 2], None, [16, 16], [0, 256, 0, 256])
    h2 = cv2.calcHist([lab2], [1, 2], None, [16, 16], [0, 256, 0, 256])
    cv2.normalize(h1, h1)
    cv2.normalize(h2, h2)
    color_sim = float(np.clip(cv2.compareHist(h1, h2, cv2.HISTCMP_CORREL), 0.0, 1.0))

    # Weighted composite similarity percentage
    composite = (hog_sim * 0.44 + lbp_sim * 0.28 + corr_sim * 0.16 + color_sim * 0.12) * 100.0
    similarity_pct = int(round(max(0.0, min(99.0, composite))))

    if similarity_pct >= 74:
        verdict = "PASS"
        headline = "Likely Same Person (Face Match)"
        summary = (
            f"Facial shape, texture, and structural features show a strong similarity of {similarity_pct}%. "
            "Note: local CV matching is a screening aid, not a biometric KYC certification."
        )
        box_color = (82, 168, 16)  # emerald BGR
    elif similarity_pct >= 58:
        verdict = "REVIEW"
        headline = "Uncertain Match — Check Manually"
        summary = (
            f"Similarity score is {similarity_pct}% (borderline). Lighting, age gap, angle, or glasses can lower matching accuracy."
        )
        box_color = (14, 158, 245)  # amber BGR
    else:
        verdict = "FAIL"
        headline = "Faces Do Not Appear to Match"
        summary = (
            f"Similarity score is low ({similarity_pct}%). Facial structure and local features differ noticeably between the two photos."
        )
        box_color = (56, 56, 220)  # red BGR

    face1_name = f"{record_id}_face1.png"
    face2_name = f"{record_id}_face2.png"
    _crop_and_annotate(img1, box1, box_color, artifacts_dir / face1_name)
    _crop_and_annotate(img2, box2, box_color, artifacts_dir / face2_name)

    checks.append({
        "name": "Facial Structure (HOG)",
        "status": "PASS" if hog_sim >= 0.72 else ("WARN" if hog_sim >= 0.56 else "FAIL"),
        "reason": f"Edge & facial geometry similarity: {round(hog_sim * 100)}%.",
    })
    checks.append({
        "name": "Micro-Texture Match (LBP)",
        "status": "PASS" if lbp_sim >= 0.75 else ("WARN" if lbp_sim >= 0.60 else "FAIL"),
        "reason": f"Local skin/feature texture similarity: {round(lbp_sim * 100)}%.",
    })
    checks.append({
        "name": "Structural Correlation",
        "status": "PASS" if corr_sim >= 0.55 else ("WARN" if corr_sim >= 0.35 else "FAIL"),
        "reason": f"Aligned luminance correlation: {round(corr_sim * 100)}%.",
    })
    checks.append({
        "name": "Color / Tone Consistency",
        "status": "INFO",
        "reason": f"Illumination-adjusted tone similarity: {round(color_sim * 100)}%.",
    })

    return {
        "verdict": verdict,
        "headline": headline,
        "summary": summary,
        "trust_score": similarity_pct,
        "checks": checks,
        "extracted": {
            "overall_similarity": f"{similarity_pct}%",
            "hog_geometry": f"{round(hog_sim * 100)}%",
            "lbp_texture": f"{round(lbp_sim * 100)}%",
            "structural_corr": f"{round(corr_sim * 100)}%",
            "tone_similarity": f"{round(color_sim * 100)}%",
            "faces_in_photo_1": count1,
            "faces_in_photo_2": count2,
            "method": "OpenCV Haar + HOG/LBP/Correlation (Local)",
        },
        "artifacts": {
            "face1": face1_name,
            "face2": face2_name,
        },
    }
