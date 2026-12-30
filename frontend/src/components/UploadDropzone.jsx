import React, { useEffect, useRef, useState } from "react";
import { FileText, Upload, X } from "lucide-react";
import { formatBytes } from "../api";

export function UploadDropzone({
  file,
  onSelect,
  onClear,
  accept = ".pdf,.docx,.jpg,.jpeg,.png",
  label = "Drop your file here, or click to browse",
  sublabel = "PDF, DOCX, JPG, or PNG • Max 20 MB",
}) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [preview, setPreview] = useState("");

  useEffect(() => {
    if (!file || !file.type?.startsWith("image/")) {
      setPreview("");
      return;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const handleFile = (f) => {
    if (f) onSelect(f);
  };

  if (file) {
    return (
      <div className="silver-glass-subtle rounded-2xl p-4 flex items-center gap-4">
        <div className="w-16 h-16 rounded-xl overflow-hidden bg-white border border-slate-200/80 flex items-center justify-center shrink-0">
          {preview ? (
            <img src={preview} alt={file.name} className="w-full h-full object-cover" />
          ) : (
            <FileText className="w-7 h-7 text-slate-700" />
          )}
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-[#0b0d12] truncate">{file.name}</p>
          <p className="mt-0.5 text-xs text-slate-500 font-mono">
            {formatBytes(file.size)} • {(file.name.split(".").pop() || "").toUpperCase()}
          </p>
        </div>
        <button
          type="button"
          onClick={onClear}
          className="p-2 rounded-xl silver-btn-secondary text-slate-600 hover:text-red-600"
          title="Remove file"
        >
          <X className="w-4 h-4" />
        </button>
      </div>
    );
  }

  return (
    <div
      onClick={() => inputRef.current?.click()}
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        handleFile(e.dataTransfer.files?.[0]);
      }}
      className={`cursor-pointer rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-all ${
        dragging
          ? "border-[#0f1117] bg-white/80 scale-[1.01]"
          : "border-slate-300/90 bg-white/45 hover:bg-white/75 hover:border-slate-400"
      }`}
    >
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="hidden"
        onChange={(e) => {
          handleFile(e.target.files?.[0]);
          e.target.value = "";
        }}
      />
      <div className="mx-auto w-12 h-12 rounded-2xl bg-gradient-to-b from-white to-slate-200/80 border border-white chrome-ring flex items-center justify-center">
        <Upload className="w-5 h-5 text-[#0f1117]" />
      </div>
      <p className="mt-3.5 text-sm font-semibold text-[#0b0d12]">{label}</p>
      <p className="mt-1 text-xs text-slate-500">{sublabel}</p>
    </div>
  );
}
