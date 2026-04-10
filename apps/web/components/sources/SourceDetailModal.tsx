"use client";

import { useEffect, useState } from "react";
import {
  useSourceActions,
  type SourceDetailResponse,
  type SourceVersionResponse,
  type SourceListResponse,
} from "@/hooks/useSources";
import { SourceStatusBadge } from "./SourceStatusBadge";

function formatBytes(bytes: number): string {
  if (bytes === 0) return "0 B";
  const k = 1024;
  const sizes = ["B", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(1))} ${sizes[i]}`;
}

function formatDateTime(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function SourceDetailModal({
  source,
  onClose,
}: {
  source: SourceListResponse;
  onClose: () => void;
}) {
  const [detail, setDetail] = useState<SourceDetailResponse | null>(null);
  const [versions, setVersions] = useState<SourceVersionResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const { fetchSourceDetail, fetchSourceVersions } = useSourceActions();

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const [d, v] = await Promise.all([
          fetchSourceDetail(source.id),
          fetchSourceVersions(source.id),
        ]);
        if (cancelled) return;
        setDetail(d);
        setVersions(v);
      } catch {
        if (!cancelled) setError("Failed to load source details");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [source.id, fetchSourceDetail, fetchSourceVersions]);

  useEffect(() => {
    function handleKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    document.addEventListener("keydown", handleKey);
    return () => document.removeEventListener("keydown", handleKey);
  }, [onClose]);

  return (
    <div
      data-testid="source-detail-modal"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="relative max-h-[80vh] w-full max-w-lg overflow-y-auto rounded-lg border border-gray-200 bg-white p-6 shadow-xl">
        <button
          type="button"
          data-testid="source-detail-close"
          onClick={onClose}
          className="absolute right-4 top-4 rounded p-1 text-gray-400 hover:bg-gray-100 hover:text-gray-600"
        >
          <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
          </svg>
        </button>

        {loading && (
          <div className="py-8 text-center text-sm text-gray-400">
            Loading...
          </div>
        )}

        {error && (
          <div className="py-8 text-center text-sm text-red-600">{error}</div>
        )}

        {!loading && !error && detail && (
          <>
            <div className="mb-4">
              <h2
                data-testid="source-detail-title"
                className="text-lg font-bold text-gray-900"
              >
                {detail.title}
              </h2>
              <div className="mt-1 flex items-center gap-2">
                <SourceStatusBadge
                  status={detail.latest_version?.ingest_status ?? null}
                />
                <span className="text-xs text-gray-400">
                  Created {formatDateTime(detail.created_at)}
                </span>
              </div>
            </div>

            <div className="space-y-3 border-t border-gray-100 pt-4">
              <div className="flex justify-between text-sm">
                <span className="text-gray-500">Type</span>
                <span className="font-medium text-gray-900 uppercase">
                  {detail.source_kind}
                </span>
              </div>

              {detail.latest_version && (
                <>
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-500">Size</span>
                    <span className="font-medium text-gray-900">
                      {formatBytes(detail.latest_version.file_size_bytes)}
                    </span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-500">MIME type</span>
                    <span className="font-medium text-gray-900">
                      {detail.latest_version.mime_type}
                    </span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-gray-500">Hash</span>
                    <span
                      className="max-w-[200px] truncate font-mono text-xs text-gray-600"
                      title={detail.latest_version.file_hash}
                    >
                      {detail.latest_version.file_hash.slice(0, 16)}...
                    </span>
                  </div>
                </>
              )}
            </div>

            {versions.length > 0 && (
              <div className="mt-6 border-t border-gray-100 pt-4">
                <h3 className="mb-3 text-sm font-semibold text-gray-700">
                  Versions ({versions.length})
                </h3>
                <div className="space-y-2">
                  {versions.map((v) => (
                    <div
                      key={v.id}
                      data-testid={`source-version-${v.version_number}`}
                      className="flex items-center justify-between rounded border border-gray-100 px-3 py-2"
                    >
                      <div>
                        <span className="text-sm font-medium text-gray-800">
                          v{v.version_number}
                        </span>
                        <span className="ml-2 text-xs text-gray-400">
                          {formatDateTime(v.created_at)}
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs text-gray-400">
                          {formatBytes(v.file_size_bytes)}
                        </span>
                        <SourceStatusBadge status={v.ingest_status} />
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
