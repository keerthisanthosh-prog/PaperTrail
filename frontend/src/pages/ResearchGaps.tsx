import React, { useEffect, useState } from "react";
import { Info, Lightbulb } from "lucide-react";
import type { PaperSummary, ResearchGapResponse } from "../types";
import { api } from "../services/api";
import { formatDate } from "../utils/format";
import { StatusBadge } from "../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState } from "../components/EmptyState";

interface ResearchGapsProps {
  papers: PaperSummary[];
  onGoToLibrary: () => void;
}

export const ResearchGaps: React.FC<ResearchGapsProps> = ({ papers, onGoToLibrary }) => {
  const completedPapers = papers.filter((p) => p.status === "completed");
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [savedAnalyses, setSavedAnalyses] = useState<ResearchGapResponse[]>([]);
  const [activeGap, setActiveGap] = useState<ResearchGapResponse | null>(null);
  const [running, setRunning] = useState(false);
  const [loadingSaved, setLoadingSaved] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listGapAnalyses()
      .then((list) => {
        setSavedAnalyses(list);
        if (list.length > 0) setActiveGap(list[0]);
      })
      .catch(() => {})
      .finally(() => setLoadingSaved(false));
  }, []);

  const togglePaper = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleAnalyseGaps = async () => {
    if (selectedIds.length < 2) return;
    setRunning(true);
    setError(null);
    try {
      const res = await api.createGapAnalysis(selectedIds);
      setSavedAnalyses((prev) => [res, ...prev]);
      setActiveGap(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to analyse research gaps.");
    } finally {
      setRunning(false);
    }
  };

  if (completedPapers.length < 2) {
    return (
      <EmptyState
        title="At least two analysed papers are required"
        description="Complete analysis for two or more papers in the Research Library to discover repeated limitations, methodological patterns, and evidence-backed research gaps."
        action={
          <button type="button" onClick={onGoToLibrary} className="pt-btn-primary">
            Go to Research Library
          </button>
        }
      />
    );
  }

  const evidenceSupported =
    activeGap?.gaps.filter((g) => g.classification === "evidence_supported") ?? [];
  const aiSuggested =
    activeGap?.gaps.filter((g) => g.classification === "ai_suggested") ?? [];

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-[#20303C]">Research Gaps</h1>
        <p className="text-sm text-[#808080]">
          Identify repeated limitations, methodological patterns, and evidence-backed research opportunities across papers.
        </p>
      </div>

      {/* Paper Selection */}
      <div className="pt-card p-4 space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
          <div className="text-sm font-medium text-[#20303C]">
            Select papers to analyse collectively ({selectedIds.length} selected, minimum 2)
          </div>
          <button
            type="button"
            disabled={selectedIds.length < 2 || running}
            onClick={handleAnalyseGaps}
            className="pt-btn-primary"
          >
            <Lightbulb className="w-4 h-4" aria-hidden="true" />
            <span>{running ? "Analysing..." : "Discover Research Gaps"}</span>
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

        {savedAnalyses.length > 0 && (
          <div className="pt-2 border-t border-[#E5E2DC] flex items-center gap-2 text-xs">
            <span className="text-[#808080]">Saved gap analyses:</span>
            <select
              aria-label="Select a saved research gap analysis"
              value={activeGap?.id ?? ""}
              onChange={(e) => {
                const found = savedAnalyses.find((g) => g.id === e.target.value);
                if (found) setActiveGap(found);
              }}
              className="pt-input text-xs py-1"
            >
              {savedAnalyses.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.paper_ids.length} papers · {g.gaps.length} gaps ({formatDate(g.created_at)})
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}
      {(running || loadingSaved) && (
        <LoadingState message="Analysing cross-paper limitations and research gaps..." />
      )}

      {!running && activeGap && (
        <div className="space-y-5">
          {/* Scope Disclaimer */}
          <div className="pt-card p-3.5 bg-[#FAF9F7] flex items-start gap-2 text-xs text-[#808080]">
            <Info className="w-4 h-4 mt-0.5 shrink-0 text-[#20303C]" aria-hidden="true" />
            <span>{activeGap.scope_disclaimer}</span>
          </div>

          {/* Cross-Paper Patterns */}
          <section className="pt-card p-5 space-y-4" aria-labelledby="sec-patterns">
            <h2 id="sec-patterns" className="text-base font-semibold text-[#20303C]">
              Cross-Paper Synthesis Patterns
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 text-sm">
              {[
                { title: "Repeated Limitations", items: activeGap.repeated_limitations },
                { title: "Commonly Used Datasets", items: activeGap.commonly_used_datasets },
                { title: "Frequently Used Algorithms", items: activeGap.frequently_used_algorithms },
                { title: "Underexplored Approaches", items: activeGap.underexplored_approaches },
                { title: "Missing or Limited Evaluations", items: activeGap.missing_or_limited_evaluations },
                { title: "Methodological Differences", items: activeGap.methodological_differences },
              ].map((group) => (
                <div key={group.title} className="p-3.5 rounded-[6px] border border-[#D0DBE3] bg-[#EEF2F5]/55">
                  <h3 className="text-xs font-semibold text-[#2D4A5E] mb-1.5">{group.title}</h3>
                  {group.items.length > 0 ? (
                    <ul className="list-disc pl-4 space-y-1 text-[#20303C]">
                      {group.items.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-xs text-[#808080]">None identified in this paper set.</p>
                  )}
                </div>
              ))}
            </div>
          </section>

          {/* Evidence-Supported Observations */}
          <section className="space-y-3" aria-labelledby="sec-ev-gaps">
            <div className="flex items-center justify-between">
              <h2 id="sec-ev-gaps" className="text-base font-semibold text-[#20303C]">
                Evidence-Supported Observations ({evidenceSupported.length})
              </h2>
              <StatusBadge label="Directly grounded in papers" tone="green" />
            </div>

            {evidenceSupported.length === 0 ? (
              <p className="text-sm text-[#808080]">
                No directly evidence-supported gaps were extracted for this set.
              </p>
            ) : (
              <div className="space-y-3">
                {evidenceSupported.map((g, idx) => (
                  <article key={idx} className="pt-card p-4 space-y-2.5 border-l-4 border-l-[#1B5E52]">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-sm font-semibold text-[#20303C]">{g.title}</h3>
                      <StatusBadge label="Evidence-supported observation" tone="green" />
                    </div>
                    <p className="text-sm text-[#20303C]">{g.description}</p>
                    <p className="text-xs text-[#808080]">
                      <strong className="text-[#20303C]">Why it matters:</strong> {g.why_opportunity}
                    </p>
                    {g.supporting_papers.length > 0 && (
                      <div className="text-xs text-[#808080]">
                        <strong className="text-[#20303C]">Supporting papers:</strong>{" "}
                        {g.supporting_papers.join("; ")}
                      </div>
                    )}
                    {g.evidence_refs.length > 0 && (
                      <div className="space-y-1.5 pt-1">
                        {g.evidence_refs.map((ref, rIdx) => (
                          <blockquote
                            key={rIdx}
                            className="text-xs text-[#20303C] border-l-2 border-[#CFCAC0] pl-3 py-0.5 bg-[#FAF9F7] rounded-r-[6px]"
                          >
                            <span className="font-medium">
                              {ref.paper_title || "Paper"}{" "}
                              {ref.page_number ? `(Page ${ref.page_number})` : ""}:
                            </span>{" "}
                            <span className="italic">"{ref.passage}"</span>
                          </blockquote>
                        ))}
                      </div>
                    )}
                  </article>
                ))}
              </div>
            )}
          </section>

          {/* AI-Generated Research Suggestions */}
          <section className="space-y-3" aria-labelledby="sec-ai-gaps">
            <div className="flex items-center justify-between">
              <h2 id="sec-ai-gaps" className="text-base font-semibold text-[#20303C]">
                AI-Generated Research Suggestions ({aiSuggested.length})
              </h2>
              <StatusBadge label="Inferred research directions" tone="amber" />
            </div>

            {aiSuggested.length === 0 ? (
              <p className="text-sm text-[#808080]">No additional AI-inferred directions generated.</p>
            ) : (
              <div className="space-y-3">
                {aiSuggested.map((g, idx) => (
                  <article
                    key={idx}
                    className="p-4 rounded-[6px] border space-y-2"
                    style={{
                      backgroundColor: "var(--pt-amber-bg)",
                      borderColor: "var(--pt-amber-border)",
                    }}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-sm font-semibold text-[#20303C]">{g.title}</h3>
                      <StatusBadge label="AI-generated suggestion" tone="amber" />
                    </div>
                    <p className="text-sm text-[#20303C]">{g.description}</p>
                    <p className="text-xs text-[#20303C]">
                      <strong>Potential research opportunity:</strong> {g.why_opportunity}
                    </p>
                  </article>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
};
