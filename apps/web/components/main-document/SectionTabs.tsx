"use client";

import { SECTION_ORDER, SECTION_TITLES, type SectionSlug, type Section } from "@/lib/main-document-types";

interface SectionTabsProps {
  activeSection: SectionSlug;
  onSectionChange: (section: SectionSlug) => void;
  sections: Section[];
}

export function SectionTabs({ activeSection, onSectionChange, sections }: SectionTabsProps) {
  return (
    <nav data-testid="section-tabs" className="flex gap-1 border-b border-gray-200">
      {SECTION_ORDER.map((slug) => {
        const section = sections.find((s) => s.section_id === slug);
        const isActive = activeSection === slug;
        const hasDraft = section?.has_pending_draft ?? false;

        return (
          <button
            key={slug}
            data-testid={`section-tab-${slug}`}
            onClick={() => onSectionChange(slug)}
            className={`relative px-4 py-2 text-sm font-medium transition-colors ${
              isActive
                ? "border-b-2 border-blue-600 text-blue-600"
                : "text-gray-600 hover:border-b-2 hover:border-gray-300 hover:text-gray-900"
            }`}
          >
            {SECTION_TITLES[slug]}
            {hasDraft && (
              <span
                data-testid={`draft-indicator-${slug}`}
                className="ml-1.5 inline-block h-2 w-2 rounded-full bg-amber-400"
                title="Has pending draft"
              />
            )}
          </button>
        );
      })}
    </nav>
  );
}
