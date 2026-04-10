"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { createClientApi } from "@/lib/client-api";
import type {
  DiffResponse,
  MainDocumentData,
  MergeResponse,
  RevertRequest,
  RevisionHistoryItem,
  Section,
  SectionSlug,
} from "@/lib/main-document-types";

const api = createClientApi();

function getBaseUrl(): string {
  return process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
}

export function useMainDocument(projectId: string | undefined) {
  const [data, setData] = useState<MainDocumentData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!projectId) {
      setLoading(false);
      return;
    }

    let cancelled = false;

    async function load() {
      setLoading(true);
      setError(null);
      try {
        const project = await api.fetch<{
          id: string;
          main_document?: { id: string; project_id: string; created_at: string; updated_at: string };
        }>(`/api/v1/projects/${projectId}`);

        const mainDoc = project.main_document;
        if (!mainDoc) {
          if (!cancelled) {
            setError("Main document not found for this project");
            setLoading(false);
          }
          return;
        }

        let sections: Section[] = [];
        try {
          sections = await api.fetch<
            {
              id: string;
              main_document_id: string;
              section_id: SectionSlug;
              title: string;
              display_order: number;
              current_version: {
                id: string;
                main_document_section_id: string;
                version_number: number;
                version_hash: string;
                content_markdown: string;
                created_by_user_id: string;
                created_at: string;
              } | null;
              has_pending_draft: boolean;
            }[]
          >(`/api/v1/main-documents/${mainDoc.id}/sections`);
        } catch {
          sections = [];
        }

        if (!cancelled) {
          setData({ main_document: mainDoc, sections });
          setLoading(false);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load main document");
          setLoading(false);
        }
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, [projectId]);

  return { data, loading, error };
}

export function useSectionHistory(mainDocumentId: string | undefined, sectionId: string | undefined) {
  const [history, setHistory] = useState<RevisionHistoryItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!mainDocumentId || !sectionId) return;

    let cancelled = false;
    setLoading(true);
    setError(null);

    api
      .fetch<RevisionHistoryItem[]>(
        `/api/v1/main-documents/${mainDocumentId}/history`
      )
      .then((items) => {
        if (!cancelled) {
          const filtered = items.filter((item) => item.section_id === sectionId);
          setHistory(filtered);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load history");
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [mainDocumentId, sectionId]);

  return { history, loading, error };
}

export function useSectionDiff(
  mainDocumentId: string | undefined,
  fromVersionId: string | undefined,
  toVersionId: string | undefined
) {
  const [diff, setDiff] = useState<DiffResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!mainDocumentId || !fromVersionId || !toVersionId) return;

    let cancelled = false;
    setLoading(true);
    setError(null);

    const params = new URLSearchParams({
      from_version_id: fromVersionId,
      to_version_id: toVersionId,
    });

    api
      .fetch<DiffResponse>(
        `/api/v1/main-documents/${mainDocumentId}/diff?${params.toString()}`
      )
      .then((result) => {
        if (!cancelled) {
          setDiff(result);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load diff");
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [mainDocumentId, fromVersionId, toVersionId]);

  return { diff, loading, error };
}

export function useRevertSection() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const revert = useCallback(
    async (sectionId: string, targetVersionId: string): Promise<MergeResponse | null> => {
      setLoading(true);
      setError(null);
      try {
        const body: RevertRequest = { target_version_id: targetVersionId };
        const result = await api.fetch<MergeResponse>(
          `/api/v1/sections/${sectionId}/revert`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
          }
        );
        setLoading(false);
        return result;
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to revert section");
        setLoading(false);
        return null;
      }
    },
    []
  );

  return { revert, loading, error };
}
