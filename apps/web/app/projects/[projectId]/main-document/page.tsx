"use client";

import { useEffect, useMemo, useState } from "react";
import { SectionTabs } from "@/components/main-document/SectionTabs";
import { SectionContent } from "@/components/main-document/SectionContent";
import { VersionHistory } from "@/components/main-document/VersionHistory";
import { ExportButton } from "@/components/export-button";
import { useMainDocument, useSectionHistory } from "@/hooks/useMainDocument";
import type { SectionSlug } from "@/lib/main-document-types";
import Link from "next/link";

export default function MainDocumentPage({
  params,
}: {
  params: { projectId: string };
}) {
  const [currentSection, setCurrentSection] = useState<SectionSlug>("overview");
  const { data, loading, error } = useMainDocument(params.projectId);

  const sections = useMemo(() => data?.sections ?? [], [data?.sections]);
  const activeSection = sections.find((section) => section.section_id === currentSection);

  useEffect(() => {
    if (activeSection || sections.length === 0) {
      return;
    }

    const firstSection = sections[0];
    if (firstSection) {
      setCurrentSection(firstSection.section_id);
    }
  }, [activeSection, sections]);

  const { history, loading: historyLoading, error: historyError } = useSectionHistory(
    data?.main_document.id,
    currentSection,
  );

  if (loading) {
    return (
      <div data-testid="main-document-loading" className="py-8 text-center text-sm text-gray-400">
        Loading document...
      </div>
    );
  }

  if (error) {
    return (
      <div data-testid="main-document-error" className="rounded border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
        {error}
      </div>
    );
  }

  return (
    <div data-testid="main-document-page">
      <div className="mb-6 flex items-center justify-between">
        <div>
          <h2 className="text-lg font-bold text-gray-900">Main Document</h2>
          <p className="mt-1 text-sm text-gray-500">
            View and manage the shared project document.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <ExportButton projectId={params.projectId} />
          <Link
            href={`/projects/${params.projectId}/drafts/new?section=${currentSection}`}
            className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            Edit Section
          </Link>
        </div>
      </div>

      <SectionTabs
        sections={sections}
        activeSection={currentSection}
        onSectionChange={setCurrentSection}
      />

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <SectionContent section={activeSection} projectId={params.projectId} />
        </div>
        <div className="lg:col-span-1">
          <VersionHistory
            history={history}
            loading={historyLoading}
            error={historyError}
            sectionId={currentSection}
            onCompare={() => {
              // Diff compare hook wiring is out of scope for export MVP.
            }}
            onRevert={() => {
              // Revert action wiring is out of scope for export MVP.
            }}
          />
        </div>
      </div>
    </div>
  );
}
