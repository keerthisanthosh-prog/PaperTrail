import React, { useState } from "react";
import {
  BookOpen,
  FileSearch,
  GitCompare,
  Lightbulb,
  FileOutput,
  Menu,
  X,
} from "lucide-react";
import type { HealthStatus, PrimarySection } from "../types";

interface LayoutProps {
  activeSection: PrimarySection;
  onNavigate: (section: PrimarySection) => void;
  health: HealthStatus | null;
  children: React.ReactNode;
}

const NAV_ITEMS: Array<{
  id: PrimarySection;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { id: "library", label: "Research Library", icon: BookOpen },
  { id: "workspace", label: "Paper Workspace", icon: FileSearch },
  { id: "compare", label: "Compare Papers", icon: GitCompare },
  { id: "gaps", label: "Research Gaps", icon: Lightbulb },
  { id: "reports", label: "Reports", icon: FileOutput },
];

export const Layout: React.FC<LayoutProps> = ({
  activeSection,
  onNavigate,
  health,
  children,
}) => {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="min-h-screen flex flex-col bg-[#F6F5F1] text-[#1D2B36]">
      <header className="bg-white border-b border-[#E4E0D8] sticky top-0 z-30 shadow-[0_1px_3px_rgba(29,43,54,0.04)]">
        <div className="h-1 bg-[#1B5E52]" aria-hidden="true" />
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between gap-4">
          <div className="flex items-center gap-6">
            <a
              href="#library"
              onClick={(e) => {
                e.preventDefault();
                onNavigate("library");
              }}
              className="flex items-center gap-2.5 font-semibold text-base tracking-tight text-[#1D2B36]"
            >
              <span
                className="w-7 h-7 rounded-[6px] bg-[#1B5E52] text-white inline-flex items-center justify-center text-xs font-semibold"
                aria-hidden="true"
              >
                PT
              </span>
              <span>PaperTrail</span>
            </a>

            <nav aria-label="Primary navigation" className="hidden md:flex items-center gap-1">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const active = activeSection === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => onNavigate(item.id)}
                    aria-current={active ? "page" : undefined}
                    className={`px-3 py-1.5 rounded-[6px] text-sm font-medium inline-flex items-center gap-1.5 transition-colors cursor-pointer ${
                      active
                        ? "bg-[#1B5E52] text-white"
                        : "text-[#1D2B36] hover:bg-[#EBF4F1] hover:text-[#1B5E52]"
                    }`}
                  >
                    <Icon className="w-4 h-4" aria-hidden="true" />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-3">
            {health && (
              <div
                className="hidden sm:flex items-center gap-2 text-xs font-medium px-2.5 py-1 rounded-[6px] border"
                style={{
                  backgroundColor: health.ai_configured
                    ? "var(--pt-accent-soft)"
                    : "var(--pt-amber-bg)",
                  borderColor: health.ai_configured
                    ? "var(--pt-accent-border)"
                    : "var(--pt-amber-border)",
                  color: health.ai_configured ? "var(--pt-accent)" : "var(--pt-amber-text)",
                }}
                title={health.ai_message}
              >
                <span
                  className="w-2 h-2 rounded-full inline-block"
                  style={{
                    backgroundColor: health.ai_configured
                      ? "var(--pt-green-text)"
                      : "var(--pt-amber-text)",
                  }}
                  aria-hidden="true"
                />
                <span>
                  {health.ai_provider} · {health.ai_model}
                </span>
              </div>
            )}

            <button
              type="button"
              className="md:hidden p-1.5 rounded-[6px] border border-[#E4E0D8] text-[#1D2B36] cursor-pointer"
              onClick={() => setMobileMenuOpen((v) => !v)}
              aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
              aria-expanded={mobileMenuOpen}
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {mobileMenuOpen && (
          <nav
            aria-label="Mobile navigation"
            className="md:hidden border-t border-[#E4E0D8] bg-white px-4 py-2 space-y-1"
          >
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = activeSection === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    onNavigate(item.id);
                    setMobileMenuOpen(false);
                  }}
                  aria-current={active ? "page" : undefined}
                  className={`w-full px-3 py-2 rounded-[6px] text-sm font-medium flex items-center gap-2 cursor-pointer ${
                    active
                      ? "bg-[#1B5E52] text-white"
                      : "text-[#1D2B36] hover:bg-[#EBF4F1]"
                  }`}
                >
                  <Icon className="w-4 h-4" aria-hidden="true" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>
        )}
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">
        {children}
      </main>
    </div>
  );
};
