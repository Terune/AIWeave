"use client";

import type { RevisionHistoryItem, SectionSlug } from "@/lib/main-document-types";

interface VersionHistoryProps {
  history: RevisionHistoryItem[];
  loading: boolean;
  error: string | null;
  sectionId: SectionSlug;
  onCompare: (fromVersionId: string, toVersionId: string) => void;
  onRevert: (versionId: string) => void;
}

export function VersionHistory({
  history,
  loading,
  error,
  sectionId,
  onCompare,
  onRevert,
}: VersionHistoryProps) {
  if (loading) {
    return (
      <div data-testid="history-loading" className="py-4 text-center text-sm text-gray-400">
        Loading version history...
      </div>
    );
  }

  if (error) {
    return (
      <div data-testid="history-error" className="rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
        {error}
      </div>
    );
  }

  if (history.length === 0) {
    return (
      <div data-testid="history-empty" className="py-4 text-center text-sm text-gray-400">
        No version history for this section.
      </div>
    );
  }

  return (
    <div data-testid="version-history" className="space-y-2">
      <h3 data-testid="history-title" className="text-sm font-semibold text-gray-700">
        Version History
      </h3>
      <ul className="space-y-1">
        {history.map((item, idx) => (
          <li
            key={item.section_version_id}
            data-testid={`history-item-${item.version_number}`}
            className="flex items-center justify-between rounded border border-gray-100 px-3 py-2 text-sm"
          >
            <div className="flex items-center gap-2">
              <span className="font-medium text-gray-700">v{item.version_number}</span>
              {item.is_revert && (
                <span className="rounded bg-amber-100 px-1.5 py-0.5 text-xs text-amber-700">
                  Revert
                </span>
              )}
              {item.merge_mode && (
                <span className="rounded bg-blue-50 px-1.5 py-0.5 text-xs text-blue-600">
                  {item.merge_mode}
                </span>
              )}
            </div>
            <div className="flex items-center gap-2">
              {item.merged_at && (
                <span className="text-xs text-gray-400">
                  {new Date(item.merged_at).toLocaleDateString()}
                </span>
              )}
              {idx > 0 && history[idx - 1] && (
                <button
                  data-testid={`compare-${item.version_number}`}
                  onClick={() =>
                    onCompare(history[idx - 1].section_version_id, item.section_version_id)
                  }
                  className="rounded px-2 py-0.5 text-xs text-blue-600 hover:bg-blue-50"
                  title={`Compare v${history[idx - 1].version_number} with v${item.version_number}`}
                >
                  Diff
                </button>
              )}
              {idx > 0 && (
                <button
                  data-testid={`revert-${item.version_number}`}
                  onClick={() => onRevert(item.section_version_id)}
                  className="rounded px-2 py-0.5 text-xs text-gray-600 hover:bg-gray-50"
                  title={`Revert to version ${item.version_number}`}
                >
                  Revert
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
