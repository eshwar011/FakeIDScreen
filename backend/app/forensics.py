"""
Visual Forensics Engine (OpenCV + Pillow).
Performs clear, deterministic image checks:
- EXIF / PNG generation chunk / C2PA AI-provenance scan
- Error Level Analysis (ELA) heatmap & localized outlier zone detection
- Spatial noise variance consistency map
- 2D FFT high-frequency spectrum analysis (smoothness / synthetic indicators)
"""
from __future__ import annotations

import io
from pathlib import Path
from typing import Any, Dict, List

import cv2
import numpy as np
from PIL import ExifTags, Image, ImageChops

AI_TAGS = [
    "midjourney", "dall-e", "dalle", "stable diffusion", "comfyui", "automatic1111",
    "firefly", "ideogram", "flux", "leonardo.ai", "imagen", "gemini", "chatgpt",
    "openai", "trainedalgorithmicmedia", "bing image creator", "novelai",
]

EDIT_TAGS = [
    "photoshop", "gimp", "canva", "pixlr", "photopea", "affinity", "lightroom",
    "picsart", "snapseed", "facetune", "illustrator", "coreldraw", "fotor",
]


def _save_heatmap(norm_arr: np.ndarray, out_path: Path) -> None:
    u8 = np.clip(norm_arr * 255.0, 0, 255).astype(np.uint8)
    colored = cv2.applyColorMap(u8, cv2.COLORMAP_INFERNO)
    cv2.imwrite(str(out_path), colored)


def analyze_image(image_path: Path, artifacts_dir: Path, record_id: str) -> Dict[str, Any]:
    checks: List[Dict[str, str]] = []
    regions: List[Dict[str, Any]] = []
    metrics: Dict[str, Any] = {}
    penalties = 0
    ela_name = ""
    noise_name = ""

    try:
        with Image.open(image_path) as pil_img:
            fmt = (pil_img.format or "UNKNOWN").upper()
            rgb = pil_img.convert("RGB")
            w, h = rgb.size
            metrics["format"] = fmt
            metrics["resolution"] = f"{w} x {h} px"

            # 1. Metadata / AI tag / Editing software check
            blob_parts: List[str] = []
            has_ai_chunk = False
            if isinstance(pil_img.info, dict):
                for k in ("parameters", "prompt", "workflow", "Software", "Description", "Comment", "Author"):
                    if k in pil_img.info and pil_img.info[k]:
                        blob_parts.append(str(pil_img.info[k])[:400])
                if "parameters" in pil_img.info or "workflow" in pil_img.info:
                    has_ai_chunk = True

            exif = pil_img.getexif()
            camera_make = ""
            software_tag = ""
            if exif and len(exif) > 0:
                for tid, val in exif.items():
                    tname = ExifTags.TAGS.get(tid, str(tid))
                    sval = str(val)[:200]
                    blob_parts.append(sval)
                    if tname == "Make":
                        camera_make = sval
                    elif tname == "Software":
                        software_tag = sval
            raw_head = image_path.read_bytes()[:262144].decode("latin-1", errors="ignore").lower()
            if "trainedalgorithmicmedia" in raw_head:
                blob_parts.append("trainedalgorithmicmedia")

            meta_blob = " ".join(blob_parts).lower()
            ai_hits = sorted(set(t for t in AI_TAGS if t in meta_blob))
            edit_hits = sorted(set(t for t in EDIT_TAGS if t in meta_blob))

            if has_ai_chunk or ai_hits:
                penalties += 60
                tag_str = ", ".join(ai_hits) if ai_hits else "AI parameter chunk"
                checks.append({
                    "name": "AI Generator Signature",
                    "status": "FAIL",
                    "reason": f"Image metadata directly references AI generation ({tag_str}).",
                })
            else:
                checks.append({
                    "name": "AI Generator Signature",
                    "status": "PASS",
                    "reason": "No embedded AI-generator watermark or Stable Diffusion/C2PA AI tag found.",
                })

            if edit_hits:
                penalties += 28
                checks.append({
                    "name": "Editing Software Trace",
                    "status": "WARN",
                    "reason": f"Metadata shows photo was saved/edited using {', '.join(edit_hits[:3]).title()}.",
                })
            elif camera_make:
                metrics["camera"] = camera_make
                checks.append({
                    "name": "Camera EXIF Metadata",
                    "status": "PASS",
                    "reason": f"Original camera metadata present ({camera_make}).",
                })
            else:
                checks.append({
                    "name": "Camera EXIF Metadata",
                    "status": "INFO",
                    "reason": "No camera EXIF header (normal for screenshots, WhatsApp photos, or downloads).",
                })

            if software_tag:
                metrics["software"] = software_tag

            # 2. Error Level Analysis (ELA)
            work = rgb.copy()
            if max(w, h) > 1600:
                work.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            work.save(buf, format="JPEG", quality=90)
            buf.seek(0)
            resaved = Image.open(buf).convert("RGB")
            diff = np.asarray(ImageChops.difference(work, resaved), dtype=np.float32)
            ela_gray = np.mean(diff, axis=2)

            ela_mean = float(np.mean(ela_gray))
            ela_p99 = float(np.percentile(ela_gray, 99))
            ela_ratio = ela_p99 / max(ela_mean, 0.5)
            metrics["ela_peak_ratio"] = round(ela_ratio, 2)

            ela_norm = np.clip(ela_gray / max(ela_p99, 12.0), 0.0, 1.0)
            ela_name = f"{record_id}_ela.png"
            _save_heatmap(ela_norm, artifacts_dir / ela_name)

            # Grid outlier detection
            gn = 8
            gh, gw = ela_gray.shape
            ch, cw = max(1, gh // gn), max(1, gw // gn)
            c_means, c_boxes = [], []
            for r in range(gn):
                for c in range(gn):
                    y0, x0 = r * ch, c * cw
                    y1 = gh if r == gn - 1 else (r + 1) * ch
                    x1 = gw if c == gn - 1 else (c + 1) * cw
                    c_means.append(float(np.mean(ela_gray[y0:y1, x0:x1])))
                    c_boxes.append((x0 / gw, y0 / gh, (x1 - x0) / gw, (y1 - y0) / gh))
            cm = np.array(c_means)
            med = float(np.median(cm))
            mad = float(np.median(np.abs(cm - med))) + 1e-5
            z = (cm - med) / (1.4826 * mad)
            outliers = sorted([i for i in range(len(z)) if z[i] > 4.5], key=lambda i: z[i], reverse=True)[:5]

            for idx in outliers:
                bx, by, bw, bh = c_boxes[idx]
                regions.append({
                    "x": round(bx * 100, 1),
                    "y": round(by * 100, 1),
                    "width": round(bw * 100, 1),
                    "height": round(bh * 100, 1),
                    "label": f"Edited/unusual compression zone (z={z[idx]:.1f})",
                })

            if fmt in ("JPEG", "JPG") and len(outliers) >= 3:
                penalties += 34
                checks.append({
                    "name": "Tampering / Edit Regions (ELA)",
                    "status": "FAIL",
                    "reason": f"Found {len(outliers)} abnormal compression regions — strong sign of pasted text or edited area.",
                })
            elif fmt in ("JPEG", "JPG") and (len(outliers) >= 1 or ela_ratio > 7.5):
                penalties += 18
                checks.append({
                    "name": "Tampering / Edit Regions (ELA)",
                    "status": "WARN",
                    "reason": f"Slight compression inconsistency ({len(outliers)} highlighted zone(s), peak {ela_ratio:.1f}x). Check ELA heatmap.",
                })
            else:
                checks.append({
                    "name": "Tampering / Edit Regions (ELA)",
                    "status": "PASS",
                    "reason": "Compression error levels look uniform across the image.",
                })

            # 3. Noise Consistency Map
            np_rgb = np.asarray(work, dtype=np.uint8)
            gray = cv2.cvtColor(np_rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
            residual = np.abs(gray - cv2.GaussianBlur(gray, (5, 5), 0))
            res_norm = np.clip(residual / max(float(np.percentile(residual, 98)), 10.0), 0.0, 1.0)
            noise_name = f"{record_id}_noise.png"
            _save_heatmap(res_norm, artifacts_dir / noise_name)

            cell_vars = [float(np.var(residual[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw])) for r in range(gn) for c in range(gn)]
            n_mean = float(np.mean(cell_vars))
            n_cv = float(np.std(cell_vars) / (n_mean + 1e-5))
            metrics["noise_cv"] = round(n_cv, 2)
            metrics["sharpness"] = round(float(cv2.Laplacian(gray, cv2.CV_32F).var()), 1)

            if n_cv > 2.6 and n_mean > 6.0:
                penalties += 16
                checks.append({
                    "name": "Noise Consistency",
                    "status": "WARN",
                    "reason": "Noticeable noise mismatch across regions (can happen with splicing or blur patches).",
                })
            else:
                checks.append({
                    "name": "Noise Consistency",
                    "status": "PASS",
                    "reason": "Image grain and surface texture look consistent across regions.",
                })

            # 4. FFT Frequency Check (synthetic smoothness hint)
            gsq = cv2.resize(gray, (512, 512))
            mag = np.log1p(np.abs(np.fft.fftshift(np.fft.fft2(gsq))))
            yy, xx = np.ogrid[:512, :512]
            rad = np.sqrt((xx - 256) ** 2 + (yy - 256) ** 2)
            hf_ratio = float(np.mean(mag[rad >= 120]) / max(float(np.mean(mag[rad < 35])), 1e-5))
            metrics["fft_hf_ratio"] = round(hf_ratio, 3)

            if hf_ratio < 0.30:
                penalties += 15
                checks.append({
                    "name": "Synthetic Smoothness (FFT)",
                    "status": "WARN",
                    "reason": "Unusually smooth frequency spectrum — sometimes seen in AI-generated or heavily filtered images.",
                })
            else:
                checks.append({
                    "name": "Synthetic Smoothness (FFT)",
                    "status": "PASS",
                    "reason": "Natural high-frequency detail present in the image spectrum.",
                })

            if w == h and w in (512, 768, 1024, 1536, 2048):
                penalties += 10
                checks.append({
                    "name": "AI Canvas Dimensions",
                    "status": "INFO",
                    "reason": f"Exact square size ({w}x{h}) is commonly used by AI image generators.",
                })

    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
            "checks": [{"name": "Image Decode", "status": "FAIL", "reason": f"Could not read image file: {exc}"}],
            "regions": [],
            "metrics": {},
            "penalties": 0,
            "ela_name": "",
            "noise_name": "",
        }

    return {
        "ok": True,
        "checks": checks,
        "regions": regions,
        "metrics": metrics,
        "penalties": min(95, penalties),
        "ela_name": ela_name,
        "noise_name": noise_name,
    }
