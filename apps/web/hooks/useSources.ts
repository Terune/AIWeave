"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { createClientApi, ClientApiError } from "@/lib/client-api";

// ---------------------------------------------------------------------------
// Types – mirrors backend Pydantic schemas
// ---------------------------------------------------------------------------

export type SourceKind = "pdf" | "md" | "txt";

export type IngestionStatus =
  | "uploaded"
  | "parsing"
  | "chunked"
  | "embedded"
  | "indexed"
  | "ready"
  | "failed";

export interface SourceListResponse {
  id: string;
  project_id: string;
  title: string;
  source_kind: SourceKind;
  is_archived: boolean;
  created_by_user_id: string;
  created_at: string;
  latest_version_id: string | null;
  latest_version_number: number | null;
  latest_storage_path: string | null;
  ingest_status: IngestionStatus | null;
}

export interface SourceVersionResponse {
  id: string;
  source_document_id: string;
  version_number: number;
  storage_path: string;
  file_hash: string;
  file_size_bytes: number;
  mime_type: string;
  uploader_user_id: string;
  ingest_status: IngestionStatus;
  created_at: string;
}

export interface SourceDetailResponse {
  id: string;
  project_id: string;
  title: string;
  source_kind: SourceKind;
  is_archived: boolean;
  created_by_user_id: string;
  created_at: string;
  latest_version: SourceVersionResponse | null;
}

export interface SourceUploadResponse {
  source_id: string;
  version_id: string;
  storage_path: string;
}

const POLL_INTERVAL_MS = 3000;
const ACTIVE_STATUSES: IngestionStatus[] = ["uploaded", "parsing", "chunked", "embedded", "indexed"];

// ---------------------------------------------------------------------------
// useSources – fetch and cache sources list with auto-polling during ingestion
// ---------------------------------------------------------------------------

export function useSources(projectId: string) {
  const [sources, setSources] = useState<SourceListResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const api = useRef(createClientApi()).current;

  const fetchSources = useCallback(async () => {
    try {
      const data = await api.fetch<SourceListResponse[]>(
        `/api/v1/projects/${projectId}/sources`,
      );
      setSources(data);
      setError(null);
    } catch (err) {
      if (err instanceof ClientApiError) {
        setError(`Failed to load sources (${err.status})`);
      } else {
        setError("Failed to load sources");
      }
    } finally {
      setLoading(false);
    }
  }, [api, projectId]);

  useEffect(() => {
    void fetchSources();
  }, [fetchSources]);

  // Poll while any source is in an active ingestion state
  useEffect(() => {
    const hasActive = sources.some(
      (s) => s.ingest_status && ACTIVE_STATUSES.includes(s.ingest_status),
    );
    if (!hasActive) return;

    const id = setInterval(() => void fetchSources(), POLL_INTERVAL_MS);
    return () => clearInterval(id);
  }, [sources, fetchSources]);

  return { sources, loading, error, refetch: fetchSources };
}

// ---------------------------------------------------------------------------
// useSourceUpload – upload with progress tracking
// ---------------------------------------------------------------------------

export interface UploadProgress {
  fileName: string;
  progress: number; // 0-100
  status: "idle" | "uploading" | "success" | "error";
  error?: string;
}

export function useSourceUpload(projectId: string) {
  const [uploads, setUploads] = useState<UploadProgress[]>([]);
  const api = useRef(createClientApi()).current;

  const upload = useCallback(
    async (files: File[]) => {
      const newUploads: UploadProgress[] = files.map((f) => ({
        fileName: f.name,
        progress: 0,
        status: "uploading" as const,
      }));
      setUploads((prev) => [...prev, ...newUploads]);

      await Promise.all(
        files.map(async (file, idx) => {
          const uploadIdx = uploads.length + idx;
          try {
            const formData = new FormData();
            formData.append("file", file);

            const { getSession } = await import("next-auth/react");
            const session = await getSession();

            await new Promise<void>((resolve, reject) => {
              const xhr = new XMLHttpRequest();
              xhr.open(
                "POST",
                `${process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000"}/api/v1/projects/${projectId}/sources`,
              );

              if (session?.user) {
                xhr.setRequestHeader("X-User-Id", session.user.id);
                xhr.setRequestHeader("X-User-Email", session.user.email);
              }

              xhr.upload.onprogress = (e) => {
                if (!e.lengthComputable) return;
                const pct = Math.round((e.loaded / e.total) * 100);
                setUploads((prev) => {
                  const next = [...prev];
                  next[uploadIdx] = { ...next[uploadIdx], progress: pct };
                  return next;
                });
              };

              xhr.onload = () => {
                if (xhr.status >= 200 && xhr.status < 300) {
                  setUploads((prev) => {
                    const next = [...prev];
                    next[uploadIdx] = {
                      ...next[uploadIdx],
                      progress: 100,
                      status: "success",
                    };
                    return next;
                  });
                  resolve();
                } else {
                  setUploads((prev) => {
                    const next = [...prev];
                    next[uploadIdx] = {
                      ...next[uploadIdx],
                      status: "error",
                      error: `Upload failed (${xhr.status})`,
                    };
                    return next;
                  });
                  reject(new Error(`Upload failed: ${xhr.status}`));
                }
              };

              xhr.onerror = () => {
                setUploads((prev) => {
                  const next = [...prev];
                  next[uploadIdx] = {
                    ...next[uploadIdx],
                    status: "error",
                    error: "Network error",
                  };
                  return next;
                });
                reject(new Error("Network error"));
              };

              xhr.send(formData);
            });
          } catch {
            // Error already handled in xhr callbacks
          }
        }),
      );
    },
    [api, projectId, uploads.length],
  );

  const clearCompleted = useCallback(() => {
    setUploads((prev) => prev.filter((u) => u.status === "uploading"));
  }, []);

  return { uploads, upload, clearCompleted };
}

// ---------------------------------------------------------------------------
// useSourceActions – archive, reingest
// ---------------------------------------------------------------------------

export function useSourceActions() {
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const api = useRef(createClientApi()).current;

  const archiveSource = useCallback(
    async (sourceId: string) => {
      setActionLoading(sourceId);
      setActionError(null);
      try {
        await api.fetch(`/api/v1/sources/${sourceId}`, { method: "DELETE" });
      } catch (err) {
        if (err instanceof ClientApiError) {
          setActionError(`Archive failed (${err.status})`);
        } else {
          setActionError("Archive failed");
        }
        throw err;
      } finally {
        setActionLoading(null);
      }
    },
    [api],
  );

  const reingestSource = useCallback(
    async (sourceId: string) => {
      setActionLoading(sourceId);
      setActionError(null);
      try {
        await api.fetch<{ job_id: string; status: IngestionStatus }>(
          `/api/v1/sources/${sourceId}/reingest`,
          { method: "POST" },
        );
      } catch (err) {
        if (err instanceof ClientApiError) {
          setActionError(`Reingest failed (${err.status})`);
        } else {
          setActionError("Reingest failed");
        }
        throw err;
      } finally {
        setActionLoading(null);
      }
    },
    [api],
  );

  const fetchSourceDetail = useCallback(
    async (sourceId: string): Promise<SourceDetailResponse> => {
      return api.fetch<SourceDetailResponse>(`/api/v1/sources/${sourceId}`);
    },
    [api],
  );

  const fetchSourceVersions = useCallback(
    async (sourceId: string): Promise<SourceVersionResponse[]> => {
      return api.fetch<SourceVersionResponse[]>(
        `/api/v1/sources/${sourceId}/versions`,
      );
    },
    [api],
  );

  return {
    actionLoading,
    actionError,
    archiveSource,
    reingestSource,
    fetchSourceDetail,
    fetchSourceVersions,
  };
}
