"use client";

import { useState, useEffect, useCallback } from "react";
import { createClientApi } from "@/lib/client-api";
import type {
  Draft,
  DraftFilters,
  DraftListResponse,
  CreateDraftInput,
  UpdateDraftInput,
  SubmitReviewInput,
  Review,
} from "@/lib/types/draft";

const api = createClientApi();

interface UseDraftsResult {
  drafts: Draft[];
  total: number;
  loading: boolean;
  error: string | null;
  refetch: () => void;
}

export function useDrafts(projectId: string, filters?: DraftFilters): UseDraftsResult {
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchDrafts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (filters?.status) params.set("status", filters.status);
      if (filters?.section) params.set("section", filters.section);
      const qs = params.toString();
      const path = `/api/v1/projects/${projectId}/drafts${qs ? `?${qs}` : ""}`;
      const data = await api.fetch<DraftListResponse>(path);
      setDrafts(data.drafts);
      setTotal(data.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load drafts");
    } finally {
      setLoading(false);
    }
  }, [projectId, filters?.status, filters?.section]);

  useEffect(() => {
    fetchDrafts();
  }, [fetchDrafts]);

  return { drafts, total, loading, error, refetch: fetchDrafts };
}

interface UseDraftResult {
  draft: Draft | null;
  loading: boolean;
  error: string | null;
  refetch: () => void;
}

export function useDraft(draftId: string): UseDraftResult {
  const [draft, setDraft] = useState<Draft | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchDraft = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.fetch<Draft>(`/api/v1/drafts/${draftId}`);
      setDraft(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load draft");
    } finally {
      setLoading(false);
    }
  }, [draftId]);

  useEffect(() => {
    fetchDraft();
  }, [fetchDraft]);

  return { draft, loading, error, refetch: fetchDraft };
}

interface UseDraftMutationsResult {
  createDraft: (projectId: string, input: CreateDraftInput) => Promise<Draft>;
  updateDraft: (draftId: string, input: UpdateDraftInput) => Promise<Draft>;
  deleteDraft: (draftId: string) => Promise<void>;
  submitting: boolean;
  error: string | null;
}

export function useDraftMutations(): UseDraftMutationsResult {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const createDraft = useCallback(async (projectId: string, input: CreateDraftInput): Promise<Draft> => {
    setSubmitting(true);
    setError(null);
    try {
      return await api.fetch<Draft>(`/api/v1/projects/${projectId}/drafts`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(input),
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to create draft";
      setError(msg);
      throw err;
    } finally {
      setSubmitting(false);
    }
  }, []);

  const updateDraft = useCallback(async (draftId: string, input: UpdateDraftInput): Promise<Draft> => {
    setSubmitting(true);
    setError(null);
    try {
      return await api.fetch<Draft>(`/api/v1/drafts/${draftId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(input),
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to update draft";
      setError(msg);
      throw err;
    } finally {
      setSubmitting(false);
    }
  }, []);

  const deleteDraft = useCallback(async (draftId: string): Promise<void> => {
    setSubmitting(true);
    setError(null);
    try {
      await api.fetch<void>(`/api/v1/drafts/${draftId}`, { method: "DELETE" });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to delete draft";
      setError(msg);
      throw err;
    } finally {
      setSubmitting(false);
    }
  }, []);

  return { createDraft, updateDraft, deleteDraft, submitting, error };
}

interface UseReviewResult {
  reviews: Review[];
  loading: boolean;
  error: string | null;
  submitReview: (draftId: string, input: SubmitReviewInput) => Promise<Review>;
  refetch: () => void;
}

export function useReview(draftId: string): UseReviewResult {
  const [reviews, setReviews] = useState<Review[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchReviews = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.fetch<Review[]>(`/api/v1/drafts/${draftId}/reviews`);
      setReviews(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load reviews");
    } finally {
      setLoading(false);
    }
  }, [draftId]);

  useEffect(() => {
    fetchReviews();
  }, [fetchReviews]);

  const submitReview = useCallback(
    async (draftIdParam: string, input: SubmitReviewInput): Promise<Review> => {
      setError(null);
      try {
        const review = await api.fetch<Review>(`/api/v1/drafts/${draftIdParam}/review`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(input),
        });
        setReviews((prev) => [...prev, review]);
        return review;
      } catch (err) {
        const msg = err instanceof Error ? err.message : "Failed to submit review";
        setError(msg);
        throw err;
      }
    },
    [],
  );

  return { reviews, loading, error, submitReview, refetch: fetchReviews };
}
