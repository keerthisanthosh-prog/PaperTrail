
import type {
  ComparisonResponse,
  HealthStatus,
  MethodologyProfileResponse,
  PaperDetail,
  PaperPage,
  PaperSummary,
  ReportResponse,
  ReproducibilityAuditResponse,
  ResearchGapResponse,
} from "../types";

const API_BASE_URL = "https://papertrail-5zxv.onrender.com";

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${url}`, init);
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body && typeof body.detail === "string") {
        detail = body.detail;
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<HealthStatus>("/api/health"),

  listPapers: (search = "") =>
    request<PaperSummary[]>(
      `/api/papers${search.trim() ? `?search=${encodeURIComponent(search.trim())}` : ""}`
    ),

  uploadPapers: async (files: File[]): Promise<{ papers: PaperSummary[]; errors: Array<{ filename: string; error: string }> }> => {
    const formData = new FormData();
    files.forEach((f) => formData.append("files", f));
    return request("/api/papers/upload", {
      method: "POST",
      body: formData,
    });
  },

  getPaper: (paperId: string) =>
    request<PaperDetail>(`/api/papers/${encodeURIComponent(paperId)}`),

  getPaperPages: (paperId: string) =>
    request<PaperPage[]>(`/api/papers/${encodeURIComponent(paperId)}/pages`),

  retryPaper: (paperId: string) =>
    request<PaperDetail>(`/api/papers/${encodeURIComponent(paperId)}/retry`, {
      method: "POST",
    }),

  deletePaper: (paperId: string) =>
    request<{ status: string; paper_id: string }>(
      `/api/papers/${encodeURIComponent(paperId)}`,
      { method: "DELETE" }
    ),

  getProfile: (paperId: string) =>
    request<MethodologyProfileResponse>(`/api/papers/${encodeURIComponent(paperId)}/profile`),

  getReproducibility: (paperId: string) =>
    request<ReproducibilityAuditResponse>(`/api/papers/${encodeURIComponent(paperId)}/reproducibility`),

  createComparison: (paperIds: string[]) =>
    request<ComparisonResponse>("/api/comparisons", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ paper_ids: paperIds }),
    }),

  listComparisons: () => request<ComparisonResponse[]>("/api/comparisons"),

  createGapAnalysis: (paperIds: string[]) =>
    request<ResearchGapResponse>("/api/gaps", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ paper_ids: paperIds }),
    }),

  listGapAnalyses: () => request<ResearchGapResponse[]>("/api/gaps"),

  createReport: (payload: {
    title: string;
    paper_ids: string[];
    comparison_id?: string | null;
    gap_analysis_id?: string | null;
    include_methodology: boolean;
    include_reproducibility: boolean;
    include_evidence: boolean;
  }) =>
    request<ReportResponse>("/api/reports", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  listReports: () => request<ReportResponse[]>("/api/reports"),

  getReportDownloadUrl: (reportId: string, format: "pdf" | "markdown") =>
    `${API_BASE_URL}/api/reports/${encodeURIComponent(reportId)}/download?format=${format}`,
};
