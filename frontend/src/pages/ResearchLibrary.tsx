import React, { useRef, useState } from "react";
import {
  FileUp,
  Search,
  RotateCw,
  Trash2,
  ArrowRight,
  AlertTriangle,
} from "lucide-react";
import type { PaperSummary } from "../types";
import { api } from "../services/api";
import { formatDate, formatFileSize } from "../utils/format";
import {
  StatusBadge,
  paperStatusLabel,
  paperStatusTone,
} from "../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState } from "../components/EmptyState";

interface ResearchLibraryProps {
  papers: PaperSummary[];
  loading: boolean;
  search: string;
  onSearchChange: (q: string) => void;
  onRefresh: () => void;
  onOpenPaper: (paperId: string) => void;
}

export const ResearchLibrary: React.FC<ResearchLibraryProps> = ({
  papers,
  loading,
  search,
  onSearchChange,
  onRefresh,
  onOpenPaper,
}) => {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploadWarnings, setUploadWarnings] = useState<Array<{ filename: string; error: string }>>([]);
  const [busyPaperId, setBusyPaperId] = useState<string | null>(null);

  const handleFiles = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    const files = Array.from(fileList);
    setError(null);
    setUploadWarnings([]);
    setUploading(true);
    try {
      const res = await api.uploadPapers(files);
      if (res.errors && res.errors.length > 0) {
        setUploadWarnings(res.errors);
      }
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to upload PDF.");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleRetry = async (paperId: string) => {
    setBusyPaperId(paperId);
    setError(null);
    try {
      await api.retryPaper(paperId);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to retry processing.");
    } finally {
      setBusyPaperId(null);
    }
  };

  const handleDelete = async (paperId: string, title: string) => {
    if (!window.confirm(`Delete "${title}" and all its extracted analysis?`)) return;
    setBusyPaperId(paperId);
    setError(null);
    try {
      await api.deletePaper(paperId);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete paper.");
    } finally {
      setBusyPaperId(null);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-[#20303C]">Research Library</h1>
          <p className="text-sm text-[#808080]">
            Upload research PDFs to extract methodologies, verify evidence, and audit reproducibility.
          </p>
        </div>

        <div>
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,application/pdf"
            multiple
            className="hidden"
            onChange={(e) => handleFiles(e.target.files)}
            aria-label="Upload PDF research papers"
          />
          <button
            type="button"
            disabled={uploading}
            onClick={() => fileInputRef.current?.click()}
            className="pt-btn-primary"
          >
            <FileUp className="w-4 h-4" aria-hidden="true" />
            <span>{uploading ? "Uploading..." : "Upload PDF Papers"}</span>
          </button>
        </div>
      </div>

      {/* Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          handleFiles(e.dataTransfer.files);
        }}
        className={`pt-card p-5 border-dashed border-2 transition-colors text-center ${
          dragActive
            ? "bg-[#EBF4F1] border-[#1B5E52]"
            : "bg-white border-[#D5CFC4] hover:border-[#1B5E52]"
        }`}
      >
        <div className="inline-flex items-center justify-center w-9 h-9 rounded-[6px] bg-[#EBF4F1] text-[#1B5E52] mb-2">
          <FileUp className="w-4 h-4" aria-hidden="true" />
        </div>
        <p className="text-sm text-[#1D2B36]">
          Drag and drop one or more PDF files here, or{" "}
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="text-[#1B5E52] underline font-medium cursor-pointer"
          >
            browse from your computer
          </button>
          .
        </p>
        <p className="text-xs text-[#68737D] mt-0.5">
          Text-based PDFs up to 50 MB. Scanned PDFs requiring OCR are detected automatically.
        </p>
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}

      {uploadWarnings.length > 0 && (
        <div
          className="p-3.5 rounded-[6px] border text-sm space-y-1"
          style={{
            backgroundColor: "var(--pt-amber-bg)",
            borderColor: "var(--pt-amber-border)",
            color: "var(--pt-amber-text)",
          }}
          role="alert"
        >
          <div className="font-medium flex items-center gap-1.5">
            <AlertTriangle className="w-4 h-4" aria-hidden="true" />
            Some files could not be uploaded:
          </div>
          <ul className="list-disc pl-5 text-xs">
            {uploadWarnings.map((w, i) => (
              <li key={i}>
                <strong>{w.filename}:</strong> {w.error}
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Search Bar */}
      <div className="relative max-w-md">
        <Search
          className="w-4 h-4 text-[#808080] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
          aria-hidden="true"
        />
        <input
          type="search"
          value={search}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search papers by title or filename..."
          aria-label="Search uploaded papers by title"
          className="pt-input w-full pl-9"
        />
      </div>

      {loading && papers.length === 0 ? (
        <LoadingState message="Loading research library..." />
      ) : papers.length === 0 ? (
        <EmptyState
          title={search.trim() ? "No matching papers found" : "No research papers uploaded yet"}
          description={
            search.trim()
              ? "Try clearing your search query or upload a new PDF."
              : "Upload one or more academic PDFs above to begin structured methodology extraction."
          }
        />
      ) : (
        <div className="pt-card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-[#E4E0D8] bg-[#EEF2F5] text-xs font-semibold text-[#2D4A5E]">
                  <th className="py-3 px-4">Paper Title</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Pages</th>
                  <th className="py-3 px-4">Uploaded</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E5E2DC] text-sm">
                {papers.map((paper) => {
                  const isBusy = busyPaperId === paper.id;
                  const canOpen = paper.status === "completed";
                  const isFailed = paper.status === "failed";

                  return (
                    <tr key={paper.id} className="hover:bg-[#FAF9F7] transition-colors">
                      <td className="py-3 px-4 max-w-md">
                        <div className="font-medium text-[#20303C]">{paper.title}</div>
                        <div className="text-xs text-[#808080] mt-0.5">
                          {paper.filename} · {formatFileSize(paper.file_size_bytes)}
                        </div>
                        {isFailed && paper.error_message && (
                          <div
                            className="mt-1.5 text-xs px-2.5 py-1.5 rounded-[6px] border"
                            style={{
                              backgroundColor: "var(--pt-red-bg)",
                              borderColor: "var(--pt-red-border)",
                              color: "var(--pt-red-text)",
                            }}
                          >
                            {paper.error_message}
                          </div>
                        )}
                      </td>
                      <td className="py-3 px-4 align-top">
                        <StatusBadge
                          label={paperStatusLabel(paper.status, paper.processing_stage)}
                          tone={paperStatusTone(paper.status)}
                        />
                      </td>
                      <td className="py-3 px-4 align-top text-[#20303C]">
                        {paper.page_count > 0 ? paper.page_count : "-"}
                      </td>
                      <td className="py-3 px-4 align-top text-[#808080] whitespace-nowrap">
                        {formatDate(paper.uploaded_at)}
                      </td>
                      <td className="py-3 px-4 align-top text-right">
                        <div className="inline-flex items-center gap-2">
                          {canOpen && (
                            <button
                              type="button"
                              onClick={() => onOpenPaper(paper.id)}
                              className="pt-btn-primary text-xs py-1 px-2.5"
                            >
                              <span>Open</span>
                              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                            </button>
                          )}
                          {isFailed && (
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() => handleRetry(paper.id)}
                              className="pt-btn-secondary text-xs py-1 px-2.5"
                            >
                              <RotateCw className="w-3.5 h-3.5" aria-hidden="true" />
                              <span>Retry</span>
                            </button>
                          )}
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => handleDelete(paper.id, paper.title)}
                            className="pt-btn-secondary text-xs py-1 px-2"
                            aria-label={`Delete ${paper.title}`}
                            title="Delete paper"
                          >
                            <Trash2 className="w-3.5 h-3.5 text-[#808080]" aria-hidden="true" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
