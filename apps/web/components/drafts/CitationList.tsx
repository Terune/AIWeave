import type { Citation } from "@/lib/types/draft";

interface CitationListProps {
  citations: Citation[];
}

export function CitationList({ citations }: CitationListProps) {
  if (citations.length === 0) {
    return (
      <div data-testid="citations-empty" className="text-sm text-gray-400 italic">
        No citations attached to this draft.
      </div>
    );
  }

  return (
    <div data-testid="citation-list" className="space-y-3">
      <h3 data-testid="citations-heading" className="text-sm font-semibold text-gray-700">
        Citations ({citations.length})
      </h3>
      {citations.map((citation) => (
        <div
          key={citation.id}
          data-testid={`citation-${citation.id}`}
          className="rounded-lg border border-gray-200 bg-gray-50 p-3"
        >
          {citation.source_title && (
            <p data-testid={`citation-source-${citation.id}`} className="text-xs font-medium text-blue-600 mb-1">
              {citation.source_title}
              {citation.page != null && <span className="text-gray-400 ml-1">p. {citation.page}</span>}
            </p>
          )}
          <blockquote className="border-l-2 border-gray-300 pl-3 text-sm text-gray-600 leading-relaxed">
            {citation.excerpt}
          </blockquote>
        </div>
      ))}
    </div>
  );
}
