import React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  HelpCircle,
  Info,
  RotateCcw,
  ShieldX,
} from "lucide-react";
import { artifactUrl, formatTime, pdfReportUrl } from "../api";

const VERDICT_META = {
  PASS: {
    icon: CheckCircle2,
    badge: "PASS",
    banner: "bg-emerald-50/90 border-emerald-200/90 text-emerald-950",
    pill: "bg-emerald-600 text-white",
    bar: "bg-emerald-600",
    scoreColor: "text-emerald-700",
  },
  REVIEW: {
    icon: AlertTriangle,
    badge: "REVIEW",
    banner: "bg-amber-50/90 border-amber-200/90 text-amber-950",
    pill: "bg-amber-600 text-white",
    bar: "bg-amber-500",
    scoreColor: "text-amber-700",
  },
  FAIL: {
    icon: ShieldX,
    badge: "FAIL",
    banner: "bg-red-50/90 border-red-200/90 text-red-950",
    pill: "bg-red-600 text-white",
    bar: "bg-red-600",
    scoreColor: "text-red-700",
  },
  INCOMPLETE: {
    icon: HelpCircle,
    badge: "INCOMPLETE",
    banner: "bg-slate-100/90 border-slate-300/90 text-slate-900",
    pill: "bg-slate-600 text-white",
    bar: "bg-slate-500",
    scoreColor: "text-slate-700",
  },
};

const ROW_STATUS = {
  PASS: "bg-emerald-50 text-emerald-700 border-emerald-200",
  WARN: "bg-amber-50 text-amber-700 border-amber-200",
  FAIL: "bg-red-50 text-red-700 border-red-200",
  INFO: "bg-slate-100 text-slate-600 border-slate-200",
};

export function VerdictView({ record, onReset }) {
  if (!record) return null;
  const vm = VERDICT_META[record.verdict] || VERDICT_META.INCOMPLETE;
  const VIcon = vm.icon;
  const arts = record.artifacts || {};
  const ext = record.extracted || {};
  const subjects = Array.isArray(ext._subjects) ? ext._subjects : [];
  const cleanFields = Object.entries(ext).filter(([k]) => !k.startsWith("_"));

  const isFaceMatch = record.mode === "face_match";
  const hasVisualMaps = Boolean(arts.ela || arts.noise);
  const origIsImage = record.mime_type?.startsWith("image/") && record.mime_type !== "image/pair";

  return (
    <div className="space-y-5">
      {/* 1. CRYSTAL-CLEAR UNMISTAKABLE VERDICT BANNER */}
      <div className={`rounded-3xl border p-6 sm:p-7 shadow-sm ${vm.banner}`}>
        <div className="flex flex-wrap items-start justify-between gap-5">
          <div className="flex items-start gap-4 min-w-0 flex-1">
            <div className={`w-12 h-12 rounded-2xl flex items-center justify-center shrink-0 ${vm.pill}`}>
              <VIcon className="w-6 h-6" />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold tracking-wider ${vm.pill}`}>
                  {vm.badge}
                </span>
                <span className="text-xs font-medium opacity-75 truncate max-w-[320px]">
                  {record.title}
                  {record.secondary_title ? ` vs ${record.secondary_title}` : ""}
                </span>
              </div>
              <h2 className="mt-2 text-2xl sm:text-3xl font-extrabold tracking-tight leading-tight">
                {record.headline}
              </h2>
              <p className="mt-1.5 text-sm leading-relaxed opacity-85 max-w-2xl">
                {record.summary}
              </p>
            </div>
          </div>

          <div className="text-left sm:text-right shrink-0">
            <p className="text-[11px] font-semibold uppercase tracking-wider opacity-65">
              {isFaceMatch ? "Face Match Score" : "Trust Score"}
            </p>
            <p className={`text-4xl sm:text-5xl font-extrabold font-mono tracking-tight ${vm.scoreColor}`}>
              {record.trust_score}%
            </p>
          </div>
        </div>

        {/* Clean Progress Bar */}
        <div className="mt-5 h-2.5 w-full rounded-full bg-black/10 overflow-hidden">
          <div
            className={`h-full rounded-full transition-all duration-700 ${vm.bar}`}
            style={{ width: `${Math.max(2, record.trust_score)}%` }}
          />
        </div>

        {/* 3 Clear Numbers */}
        <div className="mt-5 grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="rounded-2xl bg-white/75 border border-white px-4 py-3">
            <p className="text-[11px] font-medium text-slate-500 uppercase tracking-wide">Checks Passed</p>
            <p className="mt-0.5 text-base font-bold text-[#0b0d12] font-mono">
              {record.checks_passed} of {record.checks_total} passed
            </p>
          </div>
          <div className="rounded-2xl bg-white/75 border border-white px-4 py-3">
            <p className="text-[11px] font-medium text-slate-500 uppercase tracking-wide">Checked At</p>
            <p className="mt-0.5 text-sm font-semibold text-[#0b0d12]">{formatTime(record.created_at)}</p>
          </div>
          <div className="rounded-2xl bg-white/75 border border-white px-4 py-3">
            <p className="text-[11px] font-medium text-slate-500 uppercase tracking-wide">Official Status</p>
            <p className="mt-0.5 text-xs font-semibold text-[#0b0d12]">{record.official_status}</p>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="mt-5 flex flex-wrap items-center justify-end gap-2.5">
          {onReset && (
            <button onClick={onReset} className="silver-btn-secondary px-4 py-2.5 rounded-xl text-xs font-semibold inline-flex items-center gap-1.5">
              <RotateCcw className="w-3.5 h-3.5" />
              Screen Another File
            </button>
          )}
          <a
            href={pdfReportUrl(record.id)}
            className="silver-btn-primary px-5 py-2.5 rounded-xl text-xs font-semibold inline-flex items-center gap-1.5"
          >
            <Download className="w-3.5 h-3.5" />
            Download PDF Report
          </a>
        </div>
      </div>

      {/* 2. SIMPLE CHECK-BY-CHECK TABLE (Zero Confusion!) */}
      <div className="silver-glass rounded-3xl overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200/80 flex items-center justify-between">
          <h3 className="text-sm font-bold text-[#0b0d12]">Check-by-Check Breakdown</h3>
          <span className="text-xs text-slate-500">Every test performed on this file</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="bg-white/60 text-[11px] uppercase tracking-wider text-slate-500 border-b border-slate-200/70">
                <th className="px-6 py-3 font-semibold w-[220px]">Check</th>
                <th className="px-4 py-3 font-semibold w-[110px]">Result</th>
                <th className="px-6 py-3 font-semibold">Plain-English Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200/60">
              {(record.checks || []).map((c, idx) => (
                <tr key={idx} className="bg-white/35 hover:bg-white/65 transition-colors">
                  <td className="px-6 py-3.5 font-semibold text-[#0b0d12] text-xs sm:text-sm align-top">
                    {c.name}
                  </td>
                  <td className="px-4 py-3.5 align-top">
                    <span className={`inline-block px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${ROW_STATUS[c.status] || ROW_STATUS.INFO}`}>
                      {c.status}
                    </span>
                  </td>
                  <td className="px-6 py-3.5 text-xs sm:text-sm text-slate-700 leading-relaxed">
                    {c.reason}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* 3. VISUAL PROOF */}
      {isFaceMatch && (arts.face1 || arts.face2) && (
        <div className="silver-glass rounded-3xl p-6 space-y-4">
          <h3 className="text-sm font-bold text-[#0b0d12]">Detected Face Comparison</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {[
              ["ID / Reference Photo", arts.face1],
              ["Selfie / Second Photo", arts.face2],
            ].map(([lbl, key]) => (
              <div key={lbl} className="space-y-2">
                <p className="text-xs font-semibold text-slate-600">{lbl}</p>
                <div className="rounded-2xl overflow-hidden bg-slate-100 border border-slate-200 aspect-[4/3] flex items-center justify-center">
                  {key && (
                    <img
                      src={artifactUrl(record.id, lbl.startsWith("ID") ? "face1" : "face2")}
                      alt={lbl}
                      className="w-full h-full object-contain"
                    />
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {!isFaceMatch && (hasVisualMaps || origIsImage || arts.page1) && (
        <div className="silver-glass rounded-3xl p-6 space-y-4">
          <h3 className="text-sm font-bold text-[#0b0d12]">Visual Forensic Proof</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="space-y-2">
              <p className="text-xs font-semibold text-slate-600">
                {arts.page1 ? "PDF Page 1 Preview" : "Original Image + Flagged Zones"}
              </p>
              <div className="relative rounded-2xl overflow-hidden bg-slate-100 border border-slate-200 aspect-[4/3] flex items-center justify-center">
                <img
                  src={artifactUrl(record.id, arts.page1 ? "page1" : "original")}
                  alt="Preview"
                  className="w-full h-full object-contain"
                />
                {!arts.page1 &&
                  (record.regions || []).map((reg, i) => (
                    <div
                      key={i}
                      title={reg.label}
                      className="absolute border-2 border-red-600 bg-red-500/15 rounded"
                      style={{
                        left: `${reg.x}%`,
                        top: `${reg.y}%`,
                        width: `${reg.width}%`,
                        height: `${reg.height}%`,
                      }}
                    />
                  ))}
              </div>
            </div>
            {arts.ela && (
              <div className="space-y-2">
                <p className="text-xs font-semibold text-slate-600">Edit Heatmap (ELA)</p>
                <div className="rounded-2xl overflow-hidden bg-slate-950 border border-slate-200 aspect-[4/3] flex items-center justify-center">
                  <img src={artifactUrl(record.id, "ela")} alt="ELA Heatmap" className="w-full h-full object-contain" />
                </div>
              </div>
            )}
            {arts.noise && (
              <div className="space-y-2">
                <p className="text-xs font-semibold text-slate-600">Noise Pattern Map</p>
                <div className="rounded-2xl overflow-hidden bg-slate-950 border border-slate-200 aspect-[4/3] flex items-center justify-center">
                  <img src={artifactUrl(record.id, "noise")} alt="Noise Map" className="w-full h-full object-contain" />
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* 4. EXTRACTED FIELDS & SUBJECT MARKS TABLE */}
      {(cleanFields.length > 0 || subjects.length > 0) && (
        <div className="silver-glass rounded-3xl p-6 space-y-5">
          <h3 className="text-sm font-bold text-[#0b0d12]">Extracted Details</h3>
          {cleanFields.length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {cleanFields.map(([k, v]) => (
                <div key={k} className="rounded-xl bg-white/70 border border-slate-200/80 px-3.5 py-2.5">
                  <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">{k}</p>
                  <p className="mt-0.5 text-xs font-semibold text-[#0b0d12] break-words">{String(v)}</p>
                </div>
              ))}
            </div>
          )}
          {subjects.length > 0 && (
            <div className="overflow-x-auto rounded-2xl border border-slate-200/80 bg-white/60">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-100/90 text-slate-600 border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-2.5 font-semibold">Code</th>
                    <th className="px-4 py-2.5 font-semibold">Subject</th>
                    <th className="px-4 py-2.5 font-semibold text-right">Marks</th>
                    <th className="px-4 py-2.5 font-semibold text-right">Max</th>
                    <th className="px-4 py-2.5 font-semibold text-center">Grade</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200/60">
                  {subjects.map((sub, i) => (
                    <tr key={i}>
                      <td className="px-4 py-2 font-mono text-slate-500">{sub.code || "—"}</td>
                      <td className="px-4 py-2 font-medium text-[#0b0d12]">{sub.subject}</td>
                      <td className="px-4 py-2 font-mono font-bold text-right">{sub.marks}</td>
                      <td className="px-4 py-2 font-mono text-slate-500 text-right">{sub.max_marks}</td>
                      <td className="px-4 py-2 text-center font-semibold">{sub.grade || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Honest Disclaimer */}
      <div className="silver-glass-subtle rounded-2xl px-4 py-3 flex items-start gap-2.5 text-xs text-slate-600">
        <Info className="w-4 h-4 shrink-0 mt-0.5 text-slate-500" />
        <span>
          <strong className="text-[#0b0d12]">Honest Note:</strong> Automated screening highlights visual, structural, and mathematical clues. It does <strong>not</strong> replace official verification from a government agency or university portal.
        </span>
      </div>
    </div>
  );
}
