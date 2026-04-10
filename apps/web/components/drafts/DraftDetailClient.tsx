"use client";

import { useState, useEffect, useCallback } from "react";
import { useSession } from "next-auth/react";
import { useDraft, useDraftMutations, useReview } from "@/hooks/useDrafts";
import { DraftStatusBadge } from "@/components/drafts/DraftStatusBadge";
import { DraftEditor } from "@/components/drafts/DraftEditor";
import { CitationList } from "@/components/drafts/CitationList";
import { ReviewPanel } from "@/components/drafts/ReviewPanel";
import { DRAFT_SECTIONS } from "@/lib/types/draft";
import type { SubmitReviewInput, DraftSection } from "@/lib/types/draft";

interface DraftDetailClientProps {
  projectId: string;
  draftId: string;
}

function formatDateTime(dateStr: string): string {
  return new Date(dateStr).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export default function DraftDetailClient({ projectId, draftId }: DraftDetailClientProps) {
  const { data: session } = useSession();
  const currentUserId = session?.user?.id ?? "";

  const { draft, loading, error, refetch } = useDraft(draftId);
  const { reviews, submitReview } = useReview(draftId);
  const { updateDraft, submitting: mutating } = useDraftMutations();

  const [isEditing, setIsEditing] = useState(false);
  const [editTitle, setEditTitle] = useState("");
  const [editContent, setEditContent] = useState("");
  const [editSection, setEditSection] = useState<DraftSection>("overview");
  const [saveError, setSaveError] = useState<string | null>(null);

  useEffect(() => {
    if (draft) {
      setEditTitle(draft.title);
      setEditContent(draft.content);
      setEditSection(draft.section);
    }
  }, [draft]);

  const canEdit = draft && currentUserId === draft.author_id && draft.status === "pending";

  const handleSave = useCallback(async () => {
    if (!draft) return;
    setSaveError(null);
    try {
      await updateDraft(draftId, {
        title: editTitle.trim(),
        content: editContent,
        section: editSection,
      });
      setIsEditing(false);
      refetch();
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Save failed");
    }
  }, [draft, draftId, editTitle, editContent, editSection, updateDraft, refetch]);

  const handleSubmitForReview = useCallback(async () => {
    if (!draft) return;
    setSaveError(null);
    try {
      await updateDraft(draftId, { title: draft.title });
      refetch();
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Submit failed");
    }
  }, [draft, draftId, updateDraft, refetch]);

  const handleMerge = useCallback(async () => {
    setSaveError(null);
    try {
      await updateDraft(draftId, {});
      refetch();
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Merge failed");
    }
  }, [draftId, updateDraft, refetch]);

  const handleSubmitReview = useCallback(
    async (input: SubmitReviewInput) => {
      await submitReview(draftId, input);
      refetch();
    },
    [draftId, submitReview, refetch],
  );

  if (loading) {
    return (
      <div data-testid="draft-detail-loading" className="py-12 text-center text-sm text-gray-400">
        Loading draft...
      </div>
    );
  }

  if (error) {
    return (
      <div data-testid="draft-detail-error" className="rounded-lg border border-red-200 bg-red-50 p-6 text-sm text-red-600">
        {error}
      </div>
    );
  }

  if (!draft) {
    return (
      <div data-testid="draft-detail-not-found" className="py-12 text-center text-sm text-gray-400">
        Draft not found.
      </div>
    );
  }

  return (
    <div data-testid="draft-detail-content" className="space-y-6">
      <a
        href={`/projects/${projectId}/drafts`}
        data-testid="back-to-project"
        className="text-sm text-gray-500 hover:text-gray-700"
      >
        &larr; Back to Drafts
      </a>

      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0 flex-1">
          {isEditing ? (
            <input
              data-testid="draft-edit-title"
              type="text"
              value={editTitle}
              onChange={(e) => setEditTitle(e.target.value)}
              className="w-full rounded border border-gray-300 px-3 py-2 text-xl font-bold focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
            />
          ) : (
            <h2 data-testid="draft-title" className="text-xl font-bold text-gray-900">
              {draft.title}
            </h2>
          )}
          <div className="mt-2 flex items-center gap-2 text-xs text-gray-400">
            <DraftStatusBadge status={draft.status} />
            <span aria-hidden="true">&middot;</span>
            <span>
              {DRAFT_SECTIONS.find((s) => s.value === draft.section)?.label ?? draft.section}
            </span>
            <span aria-hidden="true">&middot;</span>
            <span data-testid="draft-author">
              {draft.author_name ?? draft.author_id}
            </span>
            <span aria-hidden="true">&middot;</span>
            <span data-testid="draft-created">
              Created {formatDateTime(draft.created_at)}
            </span>
            <span aria-hidden="true">&middot;</span>
            <span data-testid="draft-updated">
              Updated {formatDateTime(draft.updated_at)}
            </span>
          </div>
        </div>

        <div className="flex flex-shrink-0 gap-2">
          {canEdit && !isEditing && (
            <button
              data-testid="edit-draft-btn"
              onClick={() => setIsEditing(true)}
              className="rounded border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-600 hover:bg-gray-50"
            >
              Edit
            </button>
          )}
          {canEdit && isEditing && (
            <>
              <button
                data-testid="save-draft-btn"
                onClick={handleSave}
                disabled={mutating}
                className="rounded bg-blue-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
              >
                {mutating ? "Saving..." : "Save"}
              </button>
              <button
                data-testid="cancel-edit-btn"
                onClick={() => {
                  setIsEditing(false);
                  setEditTitle(draft.title);
                  setEditContent(draft.content);
                  setEditSection(draft.section);
                  setSaveError(null);
                }}
                className="rounded border border-gray-300 px-3 py-1.5 text-sm font-medium text-gray-600 hover:bg-gray-50"
              >
                Cancel
              </button>
            </>
          )}
        </div>
      </div>

      {isEditing && (
        <select
          data-testid="draft-edit-section"
          value={editSection}
          onChange={(e) => setEditSection(e.target.value as DraftSection)}
          className="rounded border border-gray-300 px-3 py-1.5 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
        >
          {DRAFT_SECTIONS.map((s) => (
            <option key={s.value} value={s.value}>
              {s.label}
            </option>
          ))}
        </select>
      )}

      {saveError && (
        <div data-testid="draft-save-error" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-600">
          {saveError}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-6">
          <DraftEditor
            value={isEditing ? editContent : draft.content}
            onChange={setEditContent}
            readOnly={!isEditing}
          />

          {draft.interaction && (
            <div data-testid="draft-interaction" className="rounded-lg border border-gray-200 p-4">
              <h3 data-testid="interaction-heading" className="text-sm font-semibold text-gray-700 mb-3">
                Source Interaction
              </h3>
              <div className="space-y-3">
                <div>
                  <p className="text-xs font-medium text-gray-500 mb-1">Question</p>
                  <p data-testid="interaction-question" className="text-sm text-gray-700">
                    {draft.interaction.question}
                  </p>
                </div>
                <div>
                  <p className="text-xs font-medium text-gray-500 mb-1">Answer</p>
                  <p data-testid="interaction-answer" className="text-sm text-gray-700">
                    {draft.interaction.answer}
                  </p>
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="space-y-6">
          <CitationList citations={draft.citations} />

          <ReviewPanel
            reviews={reviews}
            currentUserId={currentUserId}
            authorId={draft.author_id}
            draftStatus={draft.status}
            onSubmitReview={handleSubmitReview}
            onMerge={handleMerge}
            isSubmitting={mutating}
          />
        </div>
      </div>
    </div>
  );
}
