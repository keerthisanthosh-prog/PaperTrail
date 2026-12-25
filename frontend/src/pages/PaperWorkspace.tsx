import React, { useEffect, useState } from "react";
import { CheckCircle2, ClipboardCheck, FileText, Layers } from "lucide-react";
import type {
  MethodologyProfileResponse,
  PaperDetail,
  PaperPage,
  PaperSummary,
  ReproducibilityAuditResponse,
} from "../types";
import { api } from "../services/api";
import { formatDurationMs } from "../utils/format";
import {
  StatusBadge,
  reproducibilityLabel,
  reproducibilityTone,
} from "../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState } from "../components/EmptyState";
import { EvidenceList } from "../components/EvidenceDrawer";

interface PaperWorkspaceProps {
  papers: PaperSummary[];
  selectedPaperId: string | null;
  onSelectPaper: (paperId: string) => void;
  onGoToLibrary: () => void;
}

type WorkspaceTab = "profile" | "evidence" | "reproducibility";

export const PaperWorkspace: React.FC<PaperWorkspaceProps> = ({
  papers,
  selectedPaperId,
  onSelectPaper,
  onGoToLibrary,
}) => {
  const completedPapers = papers.filter((p) => p.status === "completed");
  const activeId =
    selectedPaperId && completedPapers.some((p) => p.id === selectedPaperId)
      ? selectedPaperId
      : completedPapers[0]?.id ?? null;

  const [tab, setTab] = useState<WorkspaceTab>("profile");
  const [detail, setDetail] = useState<PaperDetail | null>(null);
  const [profile, setProfile] = useState<MethodologyProfileResponse | null>(null);
  const [audit, setAudit] = useState<ReproducibilityAuditResponse | null>(null);
  const [pages, setPages] = useState<PaperPage[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!activeId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);

    Promise.all([
      api.getPaper(activeId),
      api.getProfile(activeId),
      api.getReproducibility(activeId),
      api.getPaperPages(activeId),
    ])
      .then(([d, p, a, pg]) => {
        if (cancelled) return;
        setDetail(d);
        setProfile(p);
        setAudit(a);
        setPages(pg);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load paper analysis.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [activeId]);

  if (completedPapers.length === 0) {
    return (
      <EmptyState
        title="No completed papers ready for inspection"
        description="Upload and analyse a PDF paper in the Research Library first to inspect its methodology profile, evidence passages, and reproducibility audit."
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
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-[#20303C]">Paper Workspace</h1>
          <p className="text-sm text-[#808080]">
            Structured methodology extraction, page-level evidence traceability, and reproducibility audit.
          </p>
        </div>

        <div className="w-full md:w-80">
          <label htmlFor="workspace-paper-select" className="sr-only">
            Select an analysed paper
          </label>
          <select
            id="workspace-paper-select"
            value={activeId ?? ""}
            onChange={(e) => onSelectPaper(e.target.value)}
            className="pt-input w-full"
          >
            {completedPapers.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title} ({p.page_count}p)
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && <ErrorBanner message={error} onDismiss={() => setError(null)} />}
      {loading && <LoadingState message="Loading methodology profile and evidence..." />}

      {!loading && detail && profile && (
        <>
          {/* Paper Metadata Header */}
          <div className="pt-card p-4 border-l-4 border-l-[#1B5E52]">
            <h2 className="text-base font-semibold text-[#1D2B36]">{detail.title}</h2>
            <div className="flex flex-wrap gap-x-3 gap-y-1.5 text-xs text-[#68737D] mt-2">
              <span className="px-2 py-0.5 rounded-[6px] bg-[#F6F5F1] border border-[#E4E0D8]">
                File: {detail.filename}
              </span>
              <span className="px-2 py-0.5 rounded-[6px] bg-[#F6F5F1] border border-[#E4E0D8]">
                Pages: {detail.page_count}
              </span>
              <span className="pt-tag-teal px-2 py-0.5 rounded-[6px] border">
                Model: {profile.ai_provider} / {profile.ai_model}
              </span>
              {detail.job && detail.job.total_time_ms > 0 && (
                <span className="px-2 py-0.5 rounded-[6px] bg-[#EEF2F5] border border-[#D0DBE3] text-[#2D4A5E]">
                  Processed in {formatDurationMs(detail.job.total_time_ms)} (
                  {detail.job.ai_requests_count} AI calls)
                </span>
              )}
            </div>
          </div>

          {/* Workspace Sub-Navigation */}
          <div role="tablist" aria-label="Paper workspace sections" className="flex flex-wrap gap-1.5 border-b border-[#E4E0D8] pb-2">
            <button
              type="button"
              role="tab"
              aria-selected={tab === "profile"}
              onClick={() => setTab("profile")}
              className={`px-3 py-1.5 rounded-[6px] text-sm font-medium inline-flex items-center gap-1.5 cursor-pointer transition-colors ${
                tab === "profile"
                  ? "bg-[#1B5E52] text-white"
                  : "text-[#1D2B36] hover:bg-[#EBF4F1] hover:text-[#1B5E52]"
              }`}
            >
              <Layers className="w-4 h-4" aria-hidden="true" />
              Methodology Profile
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={tab === "evidence"}
              onClick={() => setTab("evidence")}
              className={`px-3 py-1.5 rounded-[6px] text-sm font-medium inline-flex items-center gap-1.5 cursor-pointer transition-colors ${
                tab === "evidence"
                  ? "bg-[#1B5E52] text-white"
                  : "text-[#1D2B36] hover:bg-[#EBF4F1] hover:text-[#1B5E52]"
              }`}
            >
              <FileText className="w-4 h-4" aria-hidden="true" />
              Evidence Traceability ({profile.evidence.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={tab === "reproducibility"}
              onClick={() => setTab("reproducibility")}
              className={`px-3 py-1.5 rounded-[6px] text-sm font-medium inline-flex items-center gap-1.5 cursor-pointer transition-colors ${
                tab === "reproducibility"
                  ? "bg-[#1B5E52] text-white"
                  : "text-[#1D2B36] hover:bg-[#EBF4F1] hover:text-[#1B5E52]"
              }`}
            >
              <ClipboardCheck className="w-4 h-4" aria-hidden="true" />
              Reproducibility Audit
            </button>
          </div>

          {tab === "profile" && (
            <div className="space-y-4">
              {/* A. Research Overview */}
              <section className="pt-card overflow-hidden" aria-labelledby="sec-overview">
                <div className="px-5 py-3 bg-[#EBF4F1] border-b border-[#BBDAD2]">
                  <h3 id="sec-overview" className="text-sm font-semibold text-[#1B5E52]">
                    A. Research Overview
                  </h3>
                </div>
                <dl className="p-5 grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                  <div>
                    <dt className="text-xs font-medium text-[#808080]">Research Domain</dt>
                    <dd className="mt-0.5 text-[#20303C]">{profile.overview.research_domain}</dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium text-[#808080]">Research Problem</dt>
                    <dd className="mt-0.5 text-[#20303C]">{profile.overview.research_problem}</dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium text-[#808080]">Research Objective</dt>
                    <dd className="mt-0.5 text-[#20303C]">{profile.overview.research_objective}</dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium text-[#808080]">Main Research Contribution</dt>
                    <dd className="mt-0.5 text-[#20303C]">{profile.overview.main_contribution}</dd>
                  </div>
                </dl>
              </section>

              {/* B. Methodology Profile */}
              <section className="pt-card overflow-hidden" aria-labelledby="sec-methodology">
                <div className="px-5 py-3 bg-[#EEF2F5] border-b border-[#D0DBE3]">
                  <h3 id="sec-methodology" className="text-sm font-semibold text-[#2D4A5E]">
                    B. Methodology Profile
                  </h3>
                </div>
                <dl className="p-5 grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                  <div>
                    <dt className="text-xs font-medium text-[#808080]">Research Design</dt>
                    <dd className="mt-0.5 text-[#20303C]">{profile.methodology.research_design}</dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium text-[#808080]">Proposed Methodology</dt>
                    <dd className="mt-0.5 text-[#20303C]">{profile.methodology.proposed_methodology}</dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium text-[#808080]">Algorithms or Techniques</dt>
                    <dd className="mt-1 flex flex-wrap gap-1.5">
                      {profile.methodology.algorithms_or_techniques.length > 0 ? (
                        profile.methodology.algorithms_or_techniques.map((a, i) => (
                          <span key={i} className="pt-tag pt-tag-teal">
                            {a}
                          </span>
                        ))
                      ) : (
                        <span className="text-[#68737D]">Not specified in the paper</span>
                      )}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium text-[#68737D]">Preprocessing Techniques</dt>
                    <dd className="mt-1 flex flex-wrap gap-1.5">
                      {profile.methodology.preprocessing_techniques.length > 0 ? (
                        profile.methodology.preprocessing_techniques.map((p, i) => (
                          <span key={i} className="pt-tag">
                            {p}
                          </span>
                        ))
                      ) : (
                        <span className="text-[#68737D]">Not specified in the paper</span>
                      )}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium text-[#808080]">Dataset Name</dt>
                    <dd className="mt-0.5 text-[#20303C]">{profile.methodology.dataset_name}</dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium text-[#808080]">Dataset Source & Size</dt>
                    <dd className="mt-0.5 text-[#20303C]">
                      {profile.methodology.dataset_source} · Size: {profile.methodology.dataset_size}
                    </dd>
                  </div>
                  <div className="md:col-span-2">
                    <dt className="text-xs font-medium text-[#808080]">Experimental Setup</dt>
                    <dd className="mt-0.5 text-[#20303C]">{profile.methodology.experimental_setup}</dd>
                  </div>
                </dl>
              </section>

              {/* C. Evaluation */}
              <section className="pt-card overflow-hidden" aria-labelledby="sec-evaluation">
                <div className="px-5 py-3 bg-[#EBF4F1] border-b border-[#BBDAD2]">
                  <h3 id="sec-evaluation" className="text-sm font-semibold text-[#1B5E52]">
                    C. Evaluation
                  </h3>
                </div>
                <dl className="p-5 grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                  <div>
                    <dt className="text-xs font-medium text-[#68737D]">Evaluation Metrics</dt>
                    <dd className="mt-1 flex flex-wrap gap-1.5">
                      {profile.evaluation.evaluation_metrics.length > 0 ? (
                        profile.evaluation.evaluation_metrics.map((m, i) => (
                          <span key={i} className="pt-tag pt-tag-teal">
                            {m}
                          </span>
                        ))
                      ) : (
                        <span className="text-[#68737D]">Not specified in the paper</span>
                      )}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium text-[#68737D]">Baseline Methods</dt>
                    <dd className="mt-1 flex flex-wrap gap-1.5">
                      {profile.evaluation.baseline_methods.length > 0 ? (
                        profile.evaluation.baseline_methods.map((b, i) => (
                          <span key={i} className="pt-tag">
                            {b}
                          </span>
                        ))
                      ) : (
                        <span className="text-[#68737D]">Not specified in the paper</span>
                      )}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium text-[#808080]">Experimental Results</dt>
                    <dd className="mt-0.5 text-[#20303C]">{profile.evaluation.experimental_results}</dd>
                  </div>
                  <div>
                    <dt className="text-xs font-medium text-[#808080]">Performance Observations</dt>
                    <dd className="mt-0.5 text-[#20303C]">{profile.evaluation.performance_observations}</dd>
                  </div>
                </dl>
              </section>

              {/* D. Limitations (Author-stated vs AI-inferred) */}
              <section className="pt-card p-5 space-y-4" aria-labelledby="sec-limitations">
                <h3 id="sec-limitations" className="text-sm font-semibold text-[#20303C]">
                  D. Limitations & Future Work
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                  <div className="p-3.5 rounded-[6px] border border-[#E5E2DC] bg-[#FAF9F7]">
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-xs font-semibold text-[#20303C]">
                        Author-Stated Limitations
                      </span>
                      <StatusBadge label="Author stated" tone="green" />
                    </div>
                    {profile.limitations.author_stated_limitations.length > 0 ? (
                      <ul className="list-disc pl-4 space-y-1 text-[#20303C]">
                        {profile.limitations.author_stated_limitations.map((l, i) => (
                          <li key={i}>{l}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-[#808080]">Not specified in the paper</p>
                    )}
                  </div>

                  <div className="p-3.5 rounded-[6px] border border-[#E5E2DC] bg-[#FAF9F7]">
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-xs font-semibold text-[#20303C]">
                        Future Directions (Authors)
                      </span>
                      <StatusBadge label="Author stated" tone="green" />
                    </div>
                    {profile.limitations.future_directions_by_authors.length > 0 ? (
                      <ul className="list-disc pl-4 space-y-1 text-[#20303C]">
                        {profile.limitations.future_directions_by_authors.map((f, i) => (
                          <li key={i}>{f}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-[#808080]">Not specified in the paper</p>
                    )}
                  </div>
                </div>

                {profile.limitations.ai_inferred_observations.length > 0 && (
                  <div
                    className="p-3.5 rounded-[6px] border text-sm"
                    style={{
                      backgroundColor: "var(--pt-amber-bg)",
                      borderColor: "var(--pt-amber-border)",
                    }}
                  >
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-xs font-semibold text-[#20303C]">
                        Additional Observations Inferred by AI
                      </span>
                      <StatusBadge label="AI-inferred interpretation" tone="amber" />
                    </div>
                    <ul className="list-disc pl-4 space-y-1 text-[#20303C]">
                      {profile.limitations.ai_inferred_observations.map((obs, i) => (
                        <li key={i}>{obs}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </section>
            </div>
          )}

          {tab === "evidence" && (
            <section className="space-y-3" aria-labelledby="sec-evidence">
              <div className="flex items-center justify-between">
                <h3 id="sec-evidence" className="text-sm font-semibold text-[#20303C]">
                  E. Page-Level Evidence Traceability
                </h3>
                <span className="text-xs text-[#808080]">
                  Click any claim to inspect its supporting passage and original PDF page text.
                </span>
              </div>
              <EvidenceList evidence={profile.evidence} pages={pages} />
            </section>
          )}

          {tab === "reproducibility" && audit && (
            <section className="space-y-4" aria-labelledby="sec-repro">
              <div className="pt-card p-4 bg-[#FAF9F7] flex items-start gap-2.5 text-sm">
                <CheckCircle2 className="w-4 h-4 mt-0.5 text-[#20303C] shrink-0" aria-hidden="true" />
                <div>
                  <div className="font-medium text-[#20303C]">Documentation Completeness Audit</div>
                  <p className="text-xs text-[#808080] mt-0.5">{audit.summary_note}</p>
                </div>
              </div>

              <div className="pt-card overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-[#E5E2DC] bg-[#FAF9F7] text-xs font-medium text-[#808080]">
                        <th className="py-2.5 px-4">Criterion</th>
                        <th className="py-2.5 px-4">Status</th>
                        <th className="py-2.5 px-4">Details & Evidence</th>
                        <th className="py-2.5 px-4">Page</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#E5E2DC] text-sm">
                      {audit.criteria.map((c) => (
                        <tr key={c.key} className="align-top">
                          <td className="py-3 px-4 font-medium text-[#20303C] whitespace-nowrap">
                            {c.criterion}
                          </td>
                          <td className="py-3 px-4">
                            <StatusBadge
                              label={reproducibilityLabel(c.status)}
                              tone={reproducibilityTone(c.status)}
                            />
                          </td>
                          <td className="py-3 px-4 text-[#20303C]">
                            <div>{c.details}</div>
                            {c.evidence_passage && (
                              <blockquote className="mt-1.5 text-xs text-[#808080] border-l-2 border-[#CFCAC0] pl-2.5 italic">
                                "{c.evidence_passage}"
                              </blockquote>
                            )}
                          </td>
                          <td className="py-3 px-4 text-[#808080] whitespace-nowrap">
                            {c.page_number ? `p. ${c.page_number}` : "-"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </section>
          )}
        </>
      )}
    </div>
  );
};
