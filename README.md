# AI-Based Fake Identity & Document Screening System

Minimalist **Silver Glass** full-stack screening platform with **zero login friction**, **built-in RapidOCR** (no separate Tesseract `.exe` required!), **real image forensics (ELA + Noise + FFT)**, **ID Photo vs. Selfie Face Matching**, **Marks Card arithmetic checks**, and **crystal-clear `PASS / REVIEW / FAIL / INCOMPLETE` verdicts**.

## Included Modules
1. **Offer Letters & General Documents** (PDF/DOCX/Images) — specimen/fictional scan, editing software trace, font mixing/substitution, hidden micro-text, AI-writing check, and automatic Aadhaar/PAN checksum detection.
2. **Marks Cards & Certificates** — built-in RapidOCR reads scanned photos & image PDFs automatically, extracts student details/subjects, and verifies whether individual marks sum to the declared total.
3. **AI Image & Edit Check** — Error Level Analysis (ELA) heatmap, spatial noise map, 2D FFT smoothness check, camera EXIF, and AI generator metadata detection.
4. **Face Match (ID Photo vs. Selfie)** — OpenCV Haar face detection with annotated bounding boxes and multi-metric similarity score (HOG + LBP + correlation + tone).
5. **History & Downloadable PDF Report** — clean local SQLite history and 1-click downloadable PDF screening report.

## How to Run in VS Code (Windows)

### Step 1: Open the `FakeIDScreen` folder in VS Code.

### Step 2: Backend (Terminal 1)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
*(No `.env` setup or Tesseract install needed — RapidOCR works right out of the box!)*

### Step 3: Frontend (Terminal 2 — click `+`)
```powershell
cd frontend
npm install
npm run dev
```

### Step 4: Open **`http://localhost:5173`**
*(Next time, just double-click **`start-dev.bat`**! Do not use Live Server on port 5500.)*

## Honest Limitations
Local forensic screening detects structural, visual, and mathematical clues. It does **not** confirm official issuance with any government database or university registrar, and lightweight OpenCV face matching is a screening aid rather than biometric KYC certification.
