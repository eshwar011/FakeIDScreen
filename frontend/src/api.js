import axios from "axios";

export const api = axios.create({
  baseURL: "",
  headers: { Accept: "application/json" },
});

export function artifactUrl(recordId, key) {
  return `/api/history/${recordId}/artifact/${key}`;
}

export function pdfReportUrl(recordId) {
  return `/api/history/${recordId}/report.pdf`;
}

export function formatBytes(bytes) {
  if (!bytes && bytes !== 0) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatTime(iso) {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}
