import React, { useState } from "react";
import { ChevronDown, ChevronRight, FileText } from "lucide-react";
import type { EvidenceItem, PaperPage } from "../types";
import { StatusBadge, verificationTone } from "./StatusBadge";

interface EvidenceListProps {
  evidence: EvidenceItem[];
  pages: PaperPage[];
}

export const EvidenceList: React.FC<EvidenceListProps> = ({ evidence, pages }) => {
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [inspectingPage, setInspectingPage] = useState<number | null>(null);

  if (evidence.length === 0) {
    return (
      <p className="text-sm text-[#808080]">
        No evidence passages were extracted for this paper.
      </p>
    );
  }

  const pageMap = new Map<number, string>();
  pages.forEach((p) => pageMap.set(p.page_number, p.text_content));

  return (
    <div className="space-y-2.5">
      {evidence.map((ev, idx) => {
        const key = ev.id || `${idx}-${ev.claim.slice(0, 12)}`;
        const isOpen = expandedId === key;
        const pageText = ev.page_number ? pageMap.get(ev.page_number) : undefined;

        return (
          <div key={key} className="pt-card overflow-hidden">
            <button
              type="button"
              onClick={() => {
                setExpandedId(isOpen ? null : key);
                setInspectingPage(null);
              }}
              aria-expanded={isOpen}
              className="w-full px-4 py-3 text-left flex items-start justify-between gap-3 hover:bg-[#F7F6F4] transition-colors cursor-pointer"
            >
              <div className="flex items-start gap-2.5 min-w-0">
                {isOpen ? (
                  <ChevronDown className="w-4 h-4 mt-0.5 text-[#808080] shrink-0" aria-hidden="true" />
                ) : (
                  <ChevronRight className="w-4 h-4 mt-0.5 text-[#808080] shrink-0" aria-hidden="true" />
                )}
                <div className="min-w-0">
                  <div className="text-sm font-medium text-[#20303C]">{ev.claim}</div>
                  <div className="text-xs text-[#808080] mt-0.5 capitalize">
                    {ev.section_category.replace("_", " ")} ·{" "}
                    {ev.page_number ? `Page ${ev.page_number}` : "Page not specified"}
                  </div>
                </div>
              </div>
              <StatusBadge
                label={
                  ev.verification_status === "verified"
                    ? "Verified"
                    : ev.verification_status === "partial"
                      ? "Partial match"
                      : "Unverified"
                }
                tone={verificationTone(ev.verification_status)}
              />
            </button>

            {isOpen && (
              <div className="px-4 pb-4 pt-2 border-t border-[#E5E2DC] bg-[#FAF9F7] space-y-3">
                <div>
                  <div className="text-xs font-medium text-[#808080] mb-1">
                    Supporting passage from PDF
                  </div>
                  <blockquote className="text-sm text-[#20303C] border-l-2 border-[#CFCAC0] pl-3 py-0.5 italic">
                    "{ev.passage}"
                  </blockquote>
                </div>

                {ev.page_number && pageText && (
                  <div>
                    <button
                      type="button"
                      onClick={() =>
                        setInspectingPage(inspectingPage === ev.page_number ? null : ev.page_number)
                      }
                      className="pt-btn-secondary text-xs py-1 px-2.5"
                    >
                      <FileText className="w-3.5 h-3.5" aria-hidden="true" />
                      {inspectingPage === ev.page_number
                        ? `Hide Page ${ev.page_number} Text`
                        : `Inspect Original Page ${ev.page_number}`}
                    </button>

                    {inspectingPage === ev.page_number && (
                      <div className="mt-2.5 p-3 bg-white border border-[#E5E2DC] rounded-[6px] max-h-64 overflow-y-auto text-xs text-[#20303C] whitespace-pre-wrap leading-relaxed font-mono">
                        {pageText}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
};
