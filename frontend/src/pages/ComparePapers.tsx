import React, { useEffect, useState } from "react";
import { AlertTriangle, GitCompare } from "lucide-react";
import type { ComparisonResponse, PaperSummary } from "../types";
import { api } from "../services/api";
import { formatDate } from "../utils/format";
import {
  StatusBadge,
  comparabilityLabel,
  comparabilityTone,
} from "../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState } from "../components/EmptyState";

interface ComparePapersProps {
  papers: PaperSummary[];
  onGoToLibrary: () => void;
}

export const ComparePapers: React.FC<ComparePapersProps> = ({ papers, onGoToLibrary }) => {
  const completedPapers = papers.filter((p) => p.status === "completed");
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [savedComparisons, setSavedComparisons] = useState<ComparisonResponse[]>([]);
  const [activeComparison, setActiveComparison] = useState<ComparisonResponse | null>(null);
  const [running, setRunning] = useState(false);
  const [loadingSaved, setLoadingSaved] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listComparisons()
      .then((list) => {
        setSavedComparisons(list);
        if (list.length > 0) setActiveComparison(list[0]);
      })
      .catch(() => {})
      .finally(() => setLoadingSaved(false));
  }, []);

  const togglePaper = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleRunComparison = async () => {
    if (selectedIds.length < 2) return;
    setRunning(true);
    setError(null);
    try {
      const res = await api.createComparison(selectedIds);
      setSavedComparisons((prev) => [res, ...prev]);
      setActiveComparison(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run comparison.");
    } finally {
      setRunning(false);
    }
  };

  if (completedPapers.length < 2) {
    return (
      <EmptyState
        title="At least two analysed papers are required"
        description="Upload and complete analysis for at least two research papers in the Research Library to compare their methodologies and experimental comparability."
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
        <h1 className="text-xl font-semibold text-[#20303C]">Compare Papers</h1>
        <p className="text-sm text-[#808080]">
          Compare methodologies side by side and evaluate whether experimental results are genuinely comparable.
        </p>
      </div>

      {/* Paper Selection Card */}
      <div className="pt-card p-4 space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div className="text-sm font-medium text-[#20303C]">
            Select papers to compare ({selectedIds.length} selected, minimum 2)
          </div>
          <button
            type="button"
            disabled={selectedIds.length < 2 || running}
            onClick={handleRunComparison}
            className="pt-btn-primary"
          >
            <GitCompare className="w-4 h-4" aria-hidden="true" />
            <span>{running ? "Comparing..." : "Compare Selected Papers"}</span>
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
          {completedPapers.map((p) => {
            const checked = selectedIds.includes(p.id);
            return (
              <label
                key={p.id}
                className={`flex items-start gap-2.5 p-2.5 rounded-[6px] border cursor-pointer text-sm transition-colors ${
                  checked
                    ? "border-[#1B5E52] bg-[#EBF4F1]"
                    : "border-[#E4E0D8] bg-white hover:bg-[#FAF9F6]"
                }`}
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => togglePaper(p.id)}
                  className="mt-1"
                />
                <div className="min-w-0">
                  <div className="font-medium text-[#20303C]">{p.title}</div>
                  <div className="text-xs text-[#808080]">
                    {p.filename} · {p.page_count} pages
                  </div>
                </div>
              </label>
            );
          })}
        </div>

        {savedComparisons.length > 0 && (
          <div className="pt-2 border-t border-[#E5E2DC] flex items-center gap-2 text-xs">
            <span className="text-[#808080]">Saved comparisons:</span>
            <select
              aria-label="Select a saved comparison"
              value={activeComparison?.id ?? ""}
              onChange={(e) => {
                const found = savedComparisons.find((c) => c.id === e.target.value);
                if (found) setActiveComparison(found);
              }}
              className="pt-input text-xs py-1"
            >
              {savedComparisons.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.papers.map((p) => p.paper_title).join(" vs. ").slice(0, 75)} (
                  {formatDate(c.created_at)})
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}
      {(running || loadingSaved) && <LoadingState message="Analysing cross-paper comparability..." />}

      {!running && activeComparison && (
        <div className="space-y-4">
          {/* Experimental Comparability Assessment */}
          <section className="pt-card p-5 space-y-3" aria-labelledby="sec-comparability">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 id="sec-comparability" className="text-base font-semibold text-[#20303C]">
                Experimental Comparability Assessment
              </h2>
              <StatusBadge
                label={comparabilityLabel(activeComparison.comparability.overall_label)}
                tone={comparabilityTone(activeComparison.comparability.overall_label)}
              />
            </div>

            <p className="text-sm text-[#20303C]">
              {activeComparison.comparability.explanation}
            </p>

            <div
              className="p-3 rounded-[6px] border flex items-start gap-2 text-xs"
              style={{
                backgroundColor: "var(--pt-amber-bg)",
                borderColor: "var(--pt-amber-border)",
                color: "var(--pt-amber-text)",
              }}
            >
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
              <span>{activeComparison.comparability.ranking_warning}</span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm pt-1">
              {activeComparison.comparability.incompatibility_reasons.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold text-[#808080] mb-1">
                    Incompatibility Factors
                  </h3>
                  <ul className="list-disc pl-4 space-y-1">
                    {activeComparison.comparability.incompatibility_reasons.map((r, i) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                </div>
              )}
              {activeComparison.comparability.shared_conditions.length > 0 && (
                <div>
                  <h3 className="text-xs font-semibold text-[#808080] mb-1">
                    Shared Experimental Conditions
                  </h3>
                  <ul className="list-disc pl-4 space-y-1">
                    {activeComparison.comparability.shared_conditions.map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </section>

          {/* Structured Comparison Table */}
          <section className="pt-card overflow-hidden" aria-labelledby="sec-comp-table">
            <div className="px-4 py-3 border-b border-[#D0DBE3] bg-[#EEF2F5]">
              <h2 id="sec-comp-table" className="text-sm font-semibold text-[#2D4A5E]">
                Structured Methodology Comparison
              </h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-sm">
                <thead>
                  <tr className="border-b border-[#E5E2DC] bg-[#FAF9F7] text-xs font-medium text-[#808080]">
                    <th className="py-2.5 px-4 min-w-[170px]">Dimension</th>
                    {activeComparison.papers.map((p) => (
                      <th key={p.paper_id} className="py-2.5 px-4 min-w-[240px] text-[#20303C]">
                        {p.paper_title}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5E2DC] align-top">
                  {[
                    { label: "Research Objective", get: (p: typeof activeComparison.papers[0]) => p.research_objective },
                    { label: "Methodology", get: (p: typeof activeComparison.papers[0]) => p.research_methodology },
                    { label: "Algorithms", get: (p: typeof activeComparison.papers[0]) => p.algorithms.join(", ") || "Not specified" },
                    { label: "Datasets", get: (p: typeof activeComparison.papers[0]) => p.datasets },
                    { label: "Dataset Sizes", get: (p: typeof activeComparison.papers[0]) => p.dataset_sizes },
                    { label: "Preprocessing", get: (p: typeof activeComparison.papers[0]) => p.preprocessing_techniques.join(", ") || "Not specified" },
                    { label: "Experimental Conditions", get: (p: typeof activeComparison.papers[0]) => p.experimental_conditions },
                    { label: "Evaluation Metrics", get: (p: typeof activeComparison.papers[0]) => p.evaluation_metrics.join(", ") || "Not specified" },
                    { label: "Baseline Methods", get: (p: typeof activeComparison.papers[0]) => p.baseline_methods.join(", ") || "Not specified" },
                    { label: "Reported Results", get: (p: typeof activeComparison.papers[0]) => p.results },
                    { label: "Author-Stated Limitations", get: (p: typeof activeComparison.papers[0]) => p.author_stated_limitations.join("; ") || "Not specified" },
                  ].map((row) => (
                    <tr key={row.label}>
                      <td className="py-3 px-4 font-medium text-[#808080] bg-[#FAF9F7]">
                        {row.label}
                      </td>
                      {activeComparison.papers.map((p) => (
                        <td key={p.paper_id} className="py-3 px-4 text-[#20303C]">
                          {row.get(p)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}
    </div>
  );
};
