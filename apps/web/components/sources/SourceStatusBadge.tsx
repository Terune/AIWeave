"use client";

import type { IngestionStatus } from "@/hooks/useSources";

const STATUS_CONFIG: Record<
  IngestionStatus,
  { label: string; className: string }
> = {
  uploaded: {
    label: "Uploaded",
    className: "bg-gray-100 text-gray-700 border-gray-200",
  },
  parsing: {
    label: "Parsing",
    className: "bg-blue-50 text-blue-700 border-blue-200",
  },
  chunked: {
    label: "Chunked",
    className: "bg-indigo-50 text-indigo-700 border-indigo-200",
  },
  embedded: {
    label: "Embedded",
    className: "bg-violet-50 text-violet-700 border-violet-200",
  },
  indexed: {
    label: "Indexed",
    className: "bg-cyan-50 text-cyan-700 border-cyan-200",
  },
  ready: {
    label: "Ready",
    className: "bg-green-50 text-green-700 border-green-200",
  },
  failed: {
    label: "Failed",
    className: "bg-red-50 text-red-700 border-red-200",
  },
};

export function SourceStatusBadge({
  status,
}: {
  status: IngestionStatus | null;
}) {
  if (!status) {
    return (
      <span className="inline-flex items-center rounded-full border border-gray-200 bg-gray-50 px-2.5 py-0.5 text-xs font-medium text-gray-400">
        No version
      </span>
    );
  }

  const config = STATUS_CONFIG[status];
  const isActive = ["parsing", "chunked", "embedded", "indexed"].includes(status);

  return (
    <span
      data-testid={`status-badge-${status}`}
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium ${config.className}`}
    >
      {isActive && (
        <span className="relative flex h-1.5 w-1.5">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-current opacity-75" />
          <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-current" />
        </span>
      )}
      {config.label}
    </span>
  );
}
