"use client";

import { useState, useCallback } from "react";
import {
  useSources,
  useSourceUpload,
  useSourceActions,
  type SourceListResponse,
} from "@/hooks/useSources";
import { FileUploader } from "@/components/sources/FileUploader";
import { SourceList } from "@/components/sources/SourceList";
import { SourceDetailModal } from "@/components/sources/SourceDetailModal";

export default function SourcesPage({
  params,
}: {
  params: { projectId: string };
}) {
  const { sources, loading, error, refetch } = useSources(params.projectId);
  const { uploads, upload } = useSourceUpload(params.projectId);
  const { actionLoading, actionError, archiveSource, reingestSource } =
    useSourceActions();
  const [selectedSource, setSelectedSource] =
    useState<SourceListResponse | null>(null);

  const handleUpload = useCallback(
    async (files: File[]) => {
      await upload(files);
      await refetch();
    },
    [upload, refetch],
  );

  const handleArchive = useCallback(
    async (sourceId: string) => {
      try {
        await archiveSource(sourceId);
        await refetch();
      } catch {
        // actionError state already set
      }
    },
    [archiveSource, refetch],
  );

  const handleReingest = useCallback(
    async (sourceId: string) => {
      try {
        await reingestSource(sourceId);
        await refetch();
      } catch {
        // actionError state already set
      }
    },
    [reingestSource, refetch],
  );

  return (
    <div data-testid="sources-page">
      <div className="mb-6">
        <h2 className="text-lg font-bold text-gray-900">Sources</h2>
        <p className="mt-1 text-sm text-gray-500">
          Upload documents to use as context for AI research.
        </p>
      </div>

      <div className="mb-6">
        <FileUploader uploads={uploads} onUpload={handleUpload} />
      </div>

      {actionError && (
        <div
          data-testid="sources-action-error"
          className="mb-4 rounded border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700"
        >
          {actionError}
        </div>
      )}

      {loading ? (
        <div
          data-testid="sources-loading"
          className="py-8 text-center text-sm text-gray-400"
        >
          Loading sources...
        </div>
      ) : error ? (
        <div
          data-testid="sources-error"
          className="rounded border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          {error}
        </div>
      ) : (
        <SourceList
          sources={sources}
          onSelect={setSelectedSource}
          onArchive={handleArchive}
          onReingest={handleReingest}
          actionLoading={actionLoading}
        />
      )}

      {selectedSource && (
        <SourceDetailModal
          source={selectedSource}
          onClose={() => setSelectedSource(null)}
        />
      )}
    </div>
  );
}
