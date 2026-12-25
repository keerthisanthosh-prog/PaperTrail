import React, { useEffect, useState } from "react";
import { Download, FileText } from "lucide-react";
import type {
  ComparisonResponse,
  PaperSummary,
  ReportResponse,
  ResearchGapResponse,
} from "../types";
import { api } from "../services/api";
import { formatDate } from "../utils/format";
import { EmptyState, ErrorBanner, LoadingState } from "../components/EmptyState";

interface ReportsProps {
  papers: PaperSummary[];
  onGoToLibrary: () => void;
}

export const Reports: React.FC<ReportsProps> = ({ papers, onGoToLibrary }) => {
  const completedPapers = papers.filter((p) => p.status === "completed");
  const [title, setTitle] = useState("Research Methodology & Evidence Report");
  const [selectedPaperIds, setSelectedPaperIds] = useState<string[]>([]);
  const [comparisonId, setComparisonId] = useState<string>("");
  const [gapId, setGapId] = useState<string>("");
  const [includeMethodology, setIncludeMethodology] = useState(true);
  const [includeReproducibility, setIncludeReproducibility] = useState(true);
  const [includeEvidence, setIncludeEvidence] = useState(true);

  const [comparisons, setComparisons] = useState<ComparisonResponse[]>([]);
  const [gaps, setGaps] = useState<ResearchGapResponse[]>([]);
  const [reports, setReports] = useState<ReportResponse[]>([]);
  const [activeReport, setActiveReport] = useState<ReportResponse | null>(null);
  const [generating, setGenerating] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.listComparisons(), api.listGapAnalyses(), api.listReports()])
      .then(([c, g, r]) => {
        setComparisons(c);
        setGaps(g);
        setReports(r);
        if (r.length > 0) setActiveReport(r[0]);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const togglePaper = (id: string) => {
    setSelectedPaperIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (selectedPaperIds.length === 0 || !title.trim()) return;
    setGenerating(true);
    setError(null);
    try {
      const created = await api.createReport({
        title: title.trim(),
        paper_ids: selectedPaperIds,
        comparison_id: comparisonId || null,
        gap_analysis_id: gapId || null,
        include_methodology: includeMethodology,
        include_reproducibility: includeReproducibility,
        include_evidence: includeEvidence,
      });
      setReports((prev) => [created, ...prev]);
      setActiveReport(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate report.");
    } finally {
      setGenerating(false);
    }
  };

  if (completedPapers.length === 0) {
    return (
      <EmptyState
        title="No analysed papers available for reporting"
        description="Complete analysis for at least one paper in the Research Library before generating PDF or Markdown academic reports."
        action={
          <button type="button" onClick={onGoToLibrary} className="pt-btn-primary">
            Go to Research Library
          </button>
        }
      />
    );
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-[#20303C]">Reports</h1>
        <p className="text-sm text-[#808080]">
          Generate structured academic reports combining methodology profiles, comparisons, research gaps, reproducibility audits, and evidence references.
        </p>
      </div>

      <form onSubmit={handleGenerate} className="pt-card p-5 space-y-4">
        <div>
          <label htmlFor="report-title" className="block text-xs font-medium text-[#808080] mb-1">
            Report Title
          </label>
          <input
            id="report-title"
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            required
            className="pt-input w-full max-w-xl"
          />
        </div>

        <div>
          <div className="text-xs font-medium text-[#808080] mb-1.5">
            Include Papers ({selectedPaperIds.length} selected)
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {completedPapers.map((p) => {
              const checked = selectedPaperIds.includes(p.id);
              return (
                <label
                  key={p.id}
                  className={`flex items-center gap-2 p-2 rounded-[6px] border text-sm cursor-pointer transition-colors ${
                    checked ? "border-[#1B5E52] bg-[#EBF4F1]" : "border-[#E4E0D8] bg-white hover:bg-[#FAF9F6]"
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => togglePaper(p.id)}
                  />
                  <span className="truncate">{p.title}</span>
                </label>
              );
            })}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label htmlFor="report-comp" className="block text-xs font-medium text-[#808080] mb-1">
              Include Cross-Paper Comparison (Optional)
            </label>
            <select
              id="report-comp"
              value={comparisonId}
              onChange={(e) => setComparisonId(e.target.value)}
              className="pt-input w-full"
            >
              <option value="">None</option>
              {comparisons.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.papers.map((p) => p.paper_title).join(" vs. ").slice(0, 65)} ({formatDate(c.created_at)})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="report-gaps" className="block text-xs font-medium text-[#808080] mb-1">
              Include Research Gap Analysis (Optional)
            </label>
            <select
              id="report-gaps"
              value={gapId}
              onChange={(e) => setGapId(e.target.value)}
              className="pt-input w-full"
            >
              <option value="">None</option>
              {gaps.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.paper_ids.length} papers · {g.gaps.length} gaps ({formatDate(g.created_at)})
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex flex-wrap gap-4 text-sm">
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={includeMethodology}
              onChange={(e) => setIncludeMethodology(e.target.checked)}
            />
            Methodology Profiles
          </label>
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={includeReproducibility}
              onChange={(e) => setIncludeReproducibility(e.target.checked)}
            />
            Reproducibility Audits
          </label>
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={includeEvidence}
              onChange={(e) => setIncludeEvidence(e.target.checked)}
            />
            Evidence References
          </label>
        </div>

        <div>
          <button
            type="submit"
            disabled={selectedPaperIds.length === 0 || generating}
            className="pt-btn-primary"
          >
            <FileText className="w-4 h-4" aria-hidden="true" />
            <span>{generating ? "Generating Report..." : "Generate Report"}</span>
          </button>
        </div>
      </form>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}
      {loading && <LoadingState message="Loading saved reports..." />}

      {reports.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="pt-card p-3 space-y-2 lg:col-span-1">
            <h2 className="text-xs font-semibold text-[#808080] px-1">Generated Reports</h2>
            <div className="space-y-1">
              {reports.map((r) => {
                const isSelected = activeReport?.id === r.id;
                return (
                  <button
                    key={r.id}
                    type="button"
                    onClick={() => setActiveReport(r)}
                    className={`w-full text-left p-2.5 rounded-[6px] text-sm cursor-pointer transition-colors ${
                      isSelected ? "bg-[#1B5E52] text-white" : "hover:bg-[#EBF4F1] text-[#1D2B36]"
                    }`}
                  >
                    <div className="font-medium truncate">{r.title}</div>
                    <div className={`text-xs ${isSelected ? "text-[#DCD9D2]" : "text-[#808080]"}`}>
                      {formatDate(r.created_at)} · {r.paper_ids.length} paper(s)
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {activeReport && (
            <div className="pt-card p-5 space-y-4 lg:col-span-2">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E5E2DC] pb-3">
                <div>
                  <h2 className="text-base font-semibold text-[#20303C]">{activeReport.title}</h2>
                  <p className="text-xs text-[#808080]">
                    Created {formatDate(activeReport.created_at)}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <a
                    href={api.getReportDownloadUrl(activeReport.id, "pdf")}
                    className="pt-btn-primary text-xs py-1.5 px-3"
                  >
                    <Download className="w-3.5 h-3.5" aria-hidden="true" />
                    Export PDF
                  </a>
                  <a
                    href={api.getReportDownloadUrl(activeReport.id, "markdown")}
                    className="pt-btn-secondary text-xs py-1.5 px-3"
                  >
                    <Download className="w-3.5 h-3.5" aria-hidden="true" />
                    Export Markdown
                  </a>
                </div>
              </div>

              <pre className="text-xs text-[#20303C] bg-[#FAF9F7] border border-[#E5E2DC] rounded-[6px] p-4 max-h-[520px] overflow-auto whitespace-pre-wrap font-mono leading-relaxed">
                {activeReport.markdown_content}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
