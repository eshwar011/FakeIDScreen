import React from "react";
import { Download, Eye, Trash2 } from "lucide-react";
import { formatTime, pdfReportUrl } from "../api";

const PILL = {
  PASS: "bg-emerald-50 text-emerald-700 border-emerald-200",
  REVIEW: "bg-amber-50 text-amber-700 border-amber-200",
  FAIL: "bg-red-50 text-red-700 border-red-200",
  INCOMPLETE: "bg-slate-100 text-slate-600 border-slate-200",
};

const MODE_LABELS = {
  document: "Document",
  academic: "Marks Card",
  image: "AI Image",
  face_match: "Face Match",
};

export function HistoryList({ items, onOpen, onDelete }) {
  if (!items.length) {
    return (
      <div className="silver-glass rounded-3xl p-12 text-center">
        <p className="text-sm font-semibold text-[#0b0d12]">No screenings yet</p>
        <p className="mt-1 text-xs text-slate-500">
          Screen a document, marks card, image, or face pair to see it saved here.
        </p>
      </div>
    );
  }

  return (
    <div className="silver-glass rounded-3xl overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs sm:text-sm">
          <thead className="bg-white/60 text-[11px] uppercase tracking-wider text-slate-500 border-b border-slate-200/80">
            <tr>
              <th className="px-5 py-3.5 font-semibold">File</th>
              <th className="px-4 py-3.5 font-semibold">Type</th>
              <th className="px-4 py-3.5 font-semibold">Verdict</th>
              <th className="px-4 py-3.5 font-semibold text-right">Score</th>
              <th className="px-4 py-3.5 font-semibold">Date</th>
              <th className="px-5 py-3.5 font-semibold text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200/60">
            {items.map((rec) => (
              <tr key={rec.id} className="bg-white/30 hover:bg-white/70 transition-colors">
                <td className="px-5 py-3.5 font-semibold text-[#0b0d12] max-w-[260px] truncate">
                  {rec.title}
                  {rec.secondary_title ? ` vs ${rec.secondary_title}` : ""}
                </td>
                <td className="px-4 py-3.5 text-slate-600 whitespace-nowrap">
                  {MODE_LABELS[rec.mode] || rec.mode}
                </td>
                <td className="px-4 py-3.5">
                  <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${PILL[rec.verdict] || PILL.INCOMPLETE}`}>
                    {rec.verdict}
                  </span>
                </td>
                <td className="px-4 py-3.5 text-right font-mono font-bold text-[#0b0d12]">
                  {rec.trust_score}%
                </td>
                <td className="px-4 py-3.5 text-slate-500 whitespace-nowrap">
                  {formatTime(rec.created_at)}
                </td>
                <td className="px-5 py-3.5">
                  <div className="flex items-center justify-end gap-1.5">
                    <button
                      onClick={() => onOpen(rec)}
                      className="silver-btn-secondary p-2 rounded-lg"
                      title="View verdict"
                    >
                      <Eye className="w-3.5 h-3.5" />
                    </button>
                    <a
                      href={pdfReportUrl(rec.id)}
                      className="silver-btn-secondary p-2 rounded-lg"
                      title="Download PDF"
                    >
                      <Download className="w-3.5 h-3.5" />
                    </a>
                    <button
                      onClick={() => onDelete(rec.id)}
                      className="silver-btn-secondary p-2 rounded-lg text-slate-500 hover:text-red-600"
                      title="Delete"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
