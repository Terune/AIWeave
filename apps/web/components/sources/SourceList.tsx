"use client";

import type { SourceListResponse } from "@/hooks/useSources";
import { SourceStatusBadge } from "./SourceStatusBadge";

function FileTypeIcon({ kind }: { kind: SourceListResponse["source_kind"] }) {
  if (kind === "pdf") {
    return (
      <svg className="h-5 w-5 text-red-500" fill="currentColor" viewBox="0 0 20 20">
        <path
          fillRule="evenodd"
          d="M4 4a2 2 0 012-2h4.586A2 2 0 0112 2.586L15.414 6A2 2 0 0116 7.414V16a2 2 0 01-2 2H6a2 2 0 01-2-2V4zm2 6a1 1 0 011-1h6a1 1 0 110 2H7a1 1 0 01-1-1zm1 3a1 1 0 100 2h6a1 1 0 100-2H7z"
          clipRule="evenodd"
        />
      </svg>
    );
  }

  if (kind === "md") {
    return (
      <svg className="h-5 w-5 text-blue-500" fill="currentColor" viewBox="0 0 20 20">
        <path
          fillRule="evenodd"
          d="M4 4a2 2 0 012-2h4.586A2 2 0 0112 2.586L15.414 6A2 2 0 0116 7.414V16a2 2 0 01-2 2H6a2 2 0 01-2-2V4z"
          clipRule="evenodd"
        />
      </svg>
    );
  }

  return (
    <svg className="h-5 w-5 text-gray-400" fill="currentColor" viewBox="0 0 20 20">
      <path
        fillRule="evenodd"
        d="M4 4a2 2 0 012-2h4.586A2 2 0 0112 2.586L15.414 6A2 2 0 0116 7.414V16a2 2 0 01-2 2H6a2 2 0 01-2-2V4z"
        clipRule="evenodd"
      />
    </svg>
  );
}

function formatDate(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

export function SourceList({
  sources,
  onSelect,
  onArchive,
  onReingest,
  actionLoading,
}: {
  sources: SourceListResponse[];
  onSelect: (source: SourceListResponse) => void;
  onArchive: (sourceId: string) => void;
  onReingest: (sourceId: string) => void;
  actionLoading: string | null;
}) {
  if (sources.length === 0) {
    return (
      <div
        data-testid="sources-empty-state"
        className="rounded-lg border border-dashed border-gray-300 p-8 text-center text-gray-400"
      >
        No sources uploaded yet. Drop a file above to get started.
      </div>
    );
  }

  return (
    <div data-testid="source-list" className="space-y-2">
      {sources.map((source) => {
        const isActing = actionLoading === source.id;

        return (
          <div
            key={source.id}
            data-testid={`source-item-${source.id}`}
            className="group flex items-center gap-4 rounded-lg border border-gray-200 bg-white px-4 py-3 transition-colors hover:border-gray-300"
          >
            <button
              type="button"
              data-testid={`source-select-${source.id}`}
              onClick={() => onSelect(source)}
              className="flex flex-1 items-center gap-3 text-left"
            >
              <FileTypeIcon kind={source.source_kind} />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-gray-900">
                  {source.title}
                </p>
                <p className="text-xs text-gray-400">
                  {formatDate(source.created_at)}
                  {source.latest_version_number != null &&
                    ` \u00B7 v${source.latest_version_number}`}
                </p>
              </div>
              <SourceStatusBadge status={source.ingest_status} />
            </button>

            <div className="flex items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100">
              <button
                type="button"
                data-testid={`source-reingest-${source.id}`}
                onClick={() => onReingest(source.id)}
                disabled={isActing}
                title="Re-ingest"
                className="rounded p-1.5 text-gray-400 hover:bg-gray-100 hover:text-gray-600 disabled:opacity-50"
              >
                <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                </svg>
              </button>
              <button
                type="button"
                data-testid={`source-archive-${source.id}`}
                onClick={() => onArchive(source.id)}
                disabled={isActing}
                title="Archive"
                className="rounded p-1.5 text-gray-400 hover:bg-red-50 hover:text-red-600 disabled:opacity-50"
              >
                <svg className="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                  <path strokeLinecap="round" strokeLinejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                </svg>
              </button>
            </div>
          </div>
        );
      })}
    </div>
  );
}
