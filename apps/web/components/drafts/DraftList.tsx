"use client";

import { useState } from "react";
import type { Draft, DraftFilters, DraftSection } from "@/lib/types/draft";
import { DRAFT_STATUSES, DRAFT_SECTIONS } from "@/lib/types/draft";
import { DraftCard } from "./DraftCard";
import { useDrafts } from "@/hooks/useDrafts";
import { useDraftMutations } from "@/hooks/useDrafts";
import type { CreateDraftInput } from "@/lib/types/draft";

interface DraftListProps {
  projectId: string;
}

export function DraftList({ projectId }: DraftListProps) {
  const [statusFilter, setStatusFilter] = useState<DraftFilters["status"]>(undefined);
  const [sectionFilter, setSectionFilter] = useState<DraftFilters["section"]>(undefined);
  const { drafts, total, loading, error, refetch } = useDrafts(projectId, {
    status: statusFilter,
    section: sectionFilter,
  });

  const { createDraft, submitting } = useDraftMutations();
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newSection, setNewSection] = useState<DraftSection>("overview");
  const [createError, setCreateError] = useState<string | null>(null);

  const handleCreate = async () => {
    if (!newTitle.trim()) return;
    setCreateError(null);
    try {
      const input: CreateDraftInput = {
        title: newTitle.trim(),
        content: "",
        section: newSection,
      };
      await createDraft(projectId, input);
      setShowCreateForm(false);
      setNewTitle("");
      setNewSection("overview");
      refetch();
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : "Failed to create draft");
    }
  };

  return (
    <div data-testid="draft-list-container">
      <div className="flex items-center justify-between">
        <h2 data-testid="drafts-heading" className="text-lg font-bold text-gray-900">
          Drafts
        </h2>
        <button
          data-testid="new-draft-button"
          onClick={() => setShowCreateForm(true)}
          className="rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          New Draft
        </button>
      </div>

      {showCreateForm && (
        <div data-testid="create-draft-form" className="mt-4 rounded-lg border border-gray-200 bg-gray-50 p-4">
          <input
            data-testid="create-draft-title"
            type="text"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            placeholder="Draft title"
            className="w-full rounded border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          />
          <select
            data-testid="create-draft-section"
            value={newSection}
            onChange={(e) => setNewSection(e.target.value as DraftSection)}
            className="mt-2 rounded border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          >
            {DRAFT_SECTIONS.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
          {createError && <p className="mt-2 text-xs text-red-600">{createError}</p>}
          <div className="mt-3 flex gap-2">
            <button
              data-testid="create-draft-submit"
              onClick={handleCreate}
              disabled={submitting || !newTitle.trim()}
              className="rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {submitting ? "Creating..." : "Create"}
            </button>
            <button
              data-testid="create-draft-cancel"
              onClick={() => {
                setShowCreateForm(false);
                setNewTitle("");
                setCreateError(null);
              }}
              className="rounded border border-gray-300 px-4 py-2 text-sm font-medium text-gray-600 hover:bg-gray-100"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      <div data-testid="draft-filters" className="mt-4 flex flex-wrap gap-2">
        <select
          data-testid="filter-status"
          value={statusFilter ?? ""}
          onChange={(e) => setStatusFilter((e.target.value as DraftFilters["status"]) || undefined)}
          className="rounded border border-gray-300 px-3 py-1.5 text-sm text-gray-700 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
        >
          <option value="">All statuses</option>
          {DRAFT_STATUSES.map((s) => (
            <option key={s.value} value={s.value}>
              {s.label}
            </option>
          ))}
        </select>
        <select
          data-testid="filter-section"
          value={sectionFilter ?? ""}
          onChange={(e) => setSectionFilter((e.target.value as DraftFilters["section"]) || undefined)}
          className="rounded border border-gray-300 px-3 py-1.5 text-sm text-gray-700 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
        >
          <option value="">All sections</option>
          {DRAFT_SECTIONS.map((s) => (
            <option key={s.value} value={s.value}>
              {s.label}
            </option>
          ))}
        </select>
      </div>

      <div data-testid="draft-list" className="mt-4 space-y-3">
        {loading && (
          <div data-testid="draft-list-loading" className="py-8 text-center text-sm text-gray-400">
            Loading drafts...
          </div>
        )}
        {error && (
          <div data-testid="draft-list-error" className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-600">
            {error}
          </div>
        )}
        {!loading && !error && drafts.length === 0 && (
          <div data-testid="draft-list-empty" className="rounded-lg border border-dashed border-gray-300 p-8 text-center text-gray-400">
            No drafts yet. Create one to get started.
          </div>
        )}
        {!loading &&
          drafts.map((draft) => (
            <DraftCard key={draft.id} draft={draft} />
          ))}
      </div>

      {!loading && total > 0 && (
        <p data-testid="draft-count" className="mt-3 text-xs text-gray-400">
          {total} draft{total !== 1 ? "s" : ""}
        </p>
      )}
    </div>
  );
}
