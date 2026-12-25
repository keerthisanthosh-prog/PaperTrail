import React, { useCallback, useEffect, useState } from "react";
import type { HealthStatus, PaperSummary, PrimarySection } from "./types";
import { api } from "./services/api";
import { Layout } from "./components/Layout";
import { ResearchLibrary } from "./pages/ResearchLibrary";
import { PaperWorkspace } from "./pages/PaperWorkspace";
import { ComparePapers } from "./pages/ComparePapers";
import { ResearchGaps } from "./pages/ResearchGaps";
import { Reports } from "./pages/Reports";

export const App: React.FC = () => {
  const [section, setSection] = useState<PrimarySection>("library");
  const [papers, setPapers] = useState<PaperSummary[]>([]);
  const [loadingPapers, setLoadingPapers] = useState(true);
  const [search, setSearch] = useState("");
  const [selectedPaperId, setSelectedPaperId] = useState<string | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);

  const fetchPapers = useCallback(async () => {
    try {
      const list = await api.listPapers(search);
      setPapers(list);
    } catch {
      // handled gracefully in views
    } finally {
      setLoadingPapers(false);
    }
  }, [search]);

  useEffect(() => {
    api.health().then(setHealth).catch(() => {});
  }, []);

  useEffect(() => {
    fetchPapers();
  }, [fetchPapers]);

  // Poll automatically while any paper is actively processing
  useEffect(() => {
    const hasActive = papers.some(
      (p) => p.status === "uploaded" || p.status === "extracting" || p.status === "analysing"
    );
    if (!hasActive) return;
    const timer = window.setInterval(fetchPapers, 2500);
    return () => window.clearInterval(timer);
  }, [papers, fetchPapers]);

  const handleOpenPaper = (paperId: string) => {
    setSelectedPaperId(paperId);
    setSection("workspace");
  };

  return (
    <Layout activeSection={section} onNavigate={setSection} health={health}>
      {section === "library" && (
        <ResearchLibrary
          papers={papers}
          loading={loadingPapers}
          search={search}
          onSearchChange={setSearch}
          onRefresh={fetchPapers}
          onOpenPaper={handleOpenPaper}
        />
      )}
      {section === "workspace" && (
        <PaperWorkspace
          papers={papers}
          selectedPaperId={selectedPaperId}
          onSelectPaper={setSelectedPaperId}
          onGoToLibrary={() => setSection("library")}
        />
      )}
      {section === "compare" && (
        <ComparePapers papers={papers} onGoToLibrary={() => setSection("library")} />
      )}
      {section === "gaps" && (
        <ResearchGaps papers={papers} onGoToLibrary={() => setSection("library")} />
      )}
      {section === "reports" && (
        <Reports papers={papers} onGoToLibrary={() => setSection("library")} />
      )}
    </Layout>
  );
};

export default App;
