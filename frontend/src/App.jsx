import React, { useEffect, useState } from "react";
import {
  FileText,
  GraduationCap,
  History,
  Image as ImageIcon,
  Loader2,
  ScanFace,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { api } from "./api";
import { UploadDropzone } from "./components/UploadDropzone";
import { VerdictView } from "./components/VerdictView";
import { HistoryList } from "./components/HistoryDrawer";

const MODES = [
  {
    id: "document",
    title: "Offer Letters & Docs",
    desc: "Resumes, contracts, PDFs & auto ID checks",
    icon: FileText,
    accept: ".pdf,.docx,.jpg,.jpeg,.png",
  },
  {
    id: "academic",
    title: "Marks Cards & Certificates",
    desc: "OCR, marks sum & editing trace checks",
    icon: GraduationCap,
    accept: ".pdf,.docx,.jpg,.jpeg,.png",
  },
  {
    id: "image",
    title: "AI Image & Edit Check",
    desc: "ELA heatmap, noise map & AI tag scan",
    icon: ImageIcon,
    accept: ".jpg,.jpeg,.png",
  },
  {
    id: "face_match",
    title: "Face Match (ID vs Selfie)",
    desc: "Compare ID card photo with a live selfie",
    icon: ScanFace,
    accept: ".jpg,.jpeg,.png",
  },
];

export default function App() {
  const [tab, setTab] = useState("screen"); // screen | history
  const [mode, setMode] = useState("document");
  const [file, setFile] = useState(null);
  const [idPhoto, setIdPhoto] = useState(null);
  const [selfie, setSelfie] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [ocrReady, setOcrReady] = useState(null);

  const loadHistory = () => {
    api.get("/api/history").then((r) => setHistory(r.data || [])).catch(() => {});
  };

  useEffect(() => {
    api.get("/api/health").then((r) => setOcrReady(Boolean(r.data?.ocr_ready))).catch(() => setOcrReady(false));
    loadHistory();
  }, []);

  const currentMode = MODES.find((m) => m.id === mode) || MODES[0];

  const handleRunScreening = async () => {
    setError("");
    setLoading(true);
    setResult(null);

    try {
      let res;
      if (mode === "face_match") {
        if (!idPhoto || !selfie) {
          setError("Please upload both an ID/reference photo and a selfie photo.");
          setLoading(false);
          return;
        }
        const fd = new FormData();
        fd.append("id_photo", idPhoto);
        fd.append("selfie", selfie);
        res = await api.post("/api/face-match", fd);
      } else {
        if (!file) {
          setError("Please select or drop a file first.");
          setLoading(false);
          return;
        }
        const fd = new FormData();
        fd.append("file", file);
        fd.append("mode", mode);
        res = await api.post("/api/screen", fd);
      }
      setResult(res.data);
      loadHistory();
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Could not reach the backend server. Make sure FastAPI is running on port 8000."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleReset = () => {
    setResult(null);
    setFile(null);
    setIdPhoto(null);
    setSelfie(null);
    setError("");
  };

  const handleDelete = async (id) => {
    await api.delete(`/api/history/${id}`);
    setHistory((prev) => prev.filter((item) => item.id !== id));
    if (result?.id === id) setResult(null);
  };

  const readyToRun = mode === "face_match" ? Boolean(idPhoto && selfie) : Boolean(file);

  return (
    <div className="min-h-screen flex flex-col">
      {/* Minimalist Silver Glass Topbar */}
      <header className="sticky top-0 z-30 border-b border-white/80 bg-white/60 backdrop-blur-xl shadow-[0_1px_0_rgba(15,23,42,0.06)]">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <button
            onClick={() => {
              setTab("screen");
              setResult(null);
            }}
            className="flex items-center gap-2.5 text-left"
          >
            <div className="w-9 h-9 rounded-xl bg-gradient-to-b from-[#2b303c] to-[#0f1117] flex items-center justify-center shadow-sm">
              <ShieldCheck className="w-5 h-5 text-white" />
            </div>
            <div className="leading-tight">
              <div className="text-xs sm:text-sm font-extrabold tracking-tight text-[#0b0d12]">
                Fake Identity & Document Screening
              </div>
              <div className="text-[10px] font-medium text-slate-500 hidden sm:block">
                AI-Based Forensic Verification System
              </div>
            </div>
          </button>

          <nav className="flex items-center gap-1.5">
            <button
              onClick={() => setTab("screen")}
              className={`px-3.5 py-2 rounded-xl text-xs font-semibold transition-all ${
                tab === "screen" ? "silver-btn-primary" : "silver-btn-secondary"
              }`}
            >
              Screen
            </button>
            <button
              onClick={() => {
                setTab("history");
                loadHistory();
              }}
              className={`px-3.5 py-2 rounded-xl text-xs font-semibold inline-flex items-center gap-1.5 transition-all ${
                tab === "history" ? "silver-btn-primary" : "silver-btn-secondary"
              }`}
            >
              <History className="w-3.5 h-3.5" />
              History ({history.length})
            </button>
          </nav>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-5xl w-full mx-auto px-4 sm:px-6 py-8 sm:py-10 space-y-7">
        {tab === "history" ? (
          <div className="space-y-5">
            <div>
              <h1 className="text-2xl font-extrabold tracking-tight text-[#0b0d12]">
                Screening History
              </h1>
              <p className="mt-1 text-sm text-slate-600">
                Open any past verdict, download its PDF report, or delete it permanently.
              </p>
            </div>
            <HistoryList
              items={history}
              onOpen={(rec) => {
                setResult(rec);
                setTab("screen");
                window.scrollTo({ top: 0, behavior: "smooth" });
              }}
              onDelete={handleDelete}
            />
          </div>
        ) : result ? (
          <VerdictView record={result} onReset={handleReset} />
        ) : (
          <>
            {/* Hero Title */}
            <div className="text-center max-w-2xl mx-auto space-y-2.5">
              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white/75 border border-white chrome-ring text-[11px] font-semibold text-slate-700">
                <Sparkles className="w-3 h-3" />
                {ocrReady === true
                  ? "Built-in OCR & Visual Forensics Ready"
                  : "Local Forensic Screening System"}
              </div>
              <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-[#0b0d12] leading-tight">
                AI-Based Fake Identity & Document Screening System
              </h1>
              <p className="text-sm sm:text-base text-slate-600">
                Pick a check, drop your file, and get one crystal-clear{" "}
                <strong className="text-[#0b0d12]">PASS / REVIEW / FAIL</strong> verdict with exact reasons.
              </p>
            </div>

            {/* Step 1: Pick Mode */}
            <div className="silver-glass rounded-3xl p-5 sm:p-7 space-y-6">
              <div>
                <p className="text-[11px] font-bold uppercase tracking-widest text-slate-500 mb-3">
                  1. Choose What To Screen
                </p>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                  {MODES.map(({ id, title, desc, icon: Icon }) => {
                    const active = mode === id;
                    return (
                      <button
                        key={id}
                        type="button"
                        onClick={() => {
                          setMode(id);
                          setError("");
                        }}
                        className={`text-left p-4 rounded-2xl border transition-all ${
                          active
                            ? "bg-gradient-to-b from-[#232732] to-[#0f1117] text-white border-[#0f1117] shadow-lg"
                            : "bg-white/60 text-[#0b0d12] border-white hover:bg-white chrome-ring"
                        }`}
                      >
                        <Icon className={`w-5 h-5 ${active ? "text-white" : "text-[#0f1117]"}`} />
                        <p className="mt-3 text-xs font-bold leading-snug">{title}</p>
                        <p className={`mt-1 text-[11px] leading-snug ${active ? "text-slate-300" : "text-slate-500"}`}>
                          {desc}
                        </p>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Step 2: Upload */}
              <div>
                <p className="text-[11px] font-bold uppercase tracking-widest text-slate-500 mb-3">
                  2. Upload {mode === "face_match" ? "Both Photos" : "Your File"}
                </p>
                {mode === "face_match" ? (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <UploadDropzone
                      file={idPhoto}
                      onSelect={setIdPhoto}
                      onClear={() => setIdPhoto(null)}
                      accept=".jpg,.jpeg,.png"
                      label="ID Card / Reference Photo"
                      sublabel="Clear front-facing JPG or PNG"
                    />
                    <UploadDropzone
                      file={selfie}
                      onSelect={setSelfie}
                      onClear={() => setSelfie(null)}
                      accept=".jpg,.jpeg,.png"
                      label="Live Selfie / Second Photo"
                      sublabel="Good lighting, no sunglasses"
                    />
                  </div>
                ) : (
                  <UploadDropzone
                    file={file}
                    onSelect={setFile}
                    onClear={() => setFile(null)}
                    accept={currentMode.accept}
                    label={`Drop your ${currentMode.title.toLowerCase()} file here`}
                    sublabel={
                      mode === "image"
                        ? "JPG, JPEG, or PNG • Max 20 MB"
                        : "PDF, DOCX, JPG, or PNG • Built-in OCR reads scanned files too"
                    }
                  />
                )}
              </div>

              {error && (
                <div className="rounded-xl bg-red-50 border border-red-200 px-4 py-3 text-xs font-medium text-red-700">
                  {error}
                </div>
              )}

              {/* Step 3: Run */}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-1">
                <p className="text-xs text-slate-500">
                  Runs locally on your computer • No external API keys required
                </p>
                <button
                  id="run-screening-btn"
                  type="button"
                  disabled={!readyToRun || loading}
                  onClick={handleRunScreening}
                  className="silver-btn-primary px-7 py-3 rounded-2xl text-sm font-bold inline-flex items-center justify-center gap-2 disabled:opacity-45"
                >
                  {loading && <Loader2 className="w-4 h-4 animate-spin" />}
                  {loading ? "Screening..." : "Check Authenticity"}
                </button>
              </div>

              {loading && (
                <div className="h-2 rounded-full bg-slate-200/80 scan-shimmer" />
              )}
            </div>
          </>
        )}
      </main>

      <footer className="max-w-5xl w-full mx-auto px-4 sm:px-6 py-6 text-center text-[11px] text-slate-500">
        AI-Based Fake Identity & Document Screening System • Forensic screening results are indicators, not official government or university verification.
      </footer>
    </div>
  );
}
