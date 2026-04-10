"use client";

import type { Citation } from "@/hooks/useAskAI";

interface CitationCardProps {
  citation: Citation;
}

export function CitationCard({ citation }: CitationCardProps) {
  return (
    <div
      data-testid="citation-card"
      className="rounded-lg border border-gray-150 bg-gray-50 px-3 py-2 text-xs"
    >
      <p className="mb-1 font-medium text-gray-700">{citation.source_title}</p>
      <p className="line-clamp-3 text-gray-500">{citation.excerpt}</p>
      <p className="mt-1 text-gray-400">
        chunk:{citation.chunk_id}
      </p>
    </div>
  );
}
