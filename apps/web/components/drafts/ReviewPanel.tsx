"use client";

import { useState } from "react";
import type { Review, SubmitReviewInput } from "@/lib/types/draft";

interface ReviewPanelProps {
  reviews: Review[];
  currentUserId: string;
  authorId: string;
  draftStatus: string;
  onSubmitReview: (input: SubmitReviewInput) => Promise<void>;
  onMerge?: () => Promise<void>;
  isSubmitting: boolean;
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

export function ReviewPanel({
  reviews,
  currentUserId,
  authorId,
  draftStatus,
  onSubmitReview,
  onMerge,
  isSubmitting,
}: ReviewPanelProps) {
  const [decision, setDecision] = useState<"approve" | "reject">("approve");
  const [comment, setComment] = useState("");
  const [submitError, setSubmitError] = useState<string | null>(null);

  const isAuthor = currentUserId === authorId;
  const canReview = !isAuthor && draftStatus === "pending";
  const canMerge = isAuthor && draftStatus === "approved";
  const isLocked = draftStatus === "merged" || draftStatus === "approved";

  const handleSubmit = async () => {
    setSubmitError(null);
    try {
      const input: SubmitReviewInput = { decision };
      if (comment.trim()) input.comment = comment.trim();
      await onSubmitReview(input);
      setComment("");
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Review failed");
    }
  };

  return (
    <div data-testid="review-panel" className="space-y-4">
      <h3 data-testid="reviews-heading" className="text-sm font-semibold text-gray-700">
        Reviews {reviews.length > 0 && `(${reviews.length})`}
      </h3>

      {reviews.length > 0 && (
        <div data-testid="review-list" className="space-y-2">
          {reviews.map((review) => (
            <div
              key={review.id}
              data-testid={`review-${review.id}`}
              className={`rounded-lg border p-3 ${
                review.decision === "approve"
                  ? "border-emerald-200 bg-emerald-50"
                  : "border-red-200 bg-red-50"
              }`}
            >
              <div className="flex items-center justify-between">
                <span
                  data-testid={`review-decision-${review.id}`}
                  className={`text-xs font-semibold ${
                    review.decision === "approve" ? "text-emerald-700" : "text-red-700"
                  }`}
                >
                  {review.decision === "approve" ? "Approved" : "Rejected"}
                </span>
                <span data-testid={`review-time-${review.id}`} className="text-xs text-gray-400">
                  {formatDateTime(review.created_at)}
                </span>
              </div>
              <span data-testid={`review-reviewer-${review.id}`} className="mt-1 block text-xs text-gray-600">
                by {review.reviewer_name ?? review.reviewer_id}
              </span>
              {review.comment && (
                <p data-testid={`review-comment-${review.id}`} className="mt-2 text-sm text-gray-700">
                  {review.comment}
                </p>
              )}
            </div>
          ))}
        </div>
      )}

      {canReview && (
        <div data-testid="review-form" className="rounded-lg border border-gray-200 bg-gray-50 p-4">
          <div className="flex gap-2 mb-3">
            <button
              data-testid="review-approve-btn"
              onClick={() => setDecision("approve")}
              className={`rounded px-3 py-1.5 text-sm font-medium transition-colors ${
                decision === "approve"
                  ? "bg-emerald-600 text-white"
                  : "bg-white border border-gray-300 text-gray-600 hover:bg-gray-100"
              }`}
            >
              Approve
            </button>
            <button
              data-testid="review-reject-btn"
              onClick={() => setDecision("reject")}
              className={`rounded px-3 py-1.5 text-sm font-medium transition-colors ${
                decision === "reject"
                  ? "bg-red-600 text-white"
                  : "bg-white border border-gray-300 text-gray-600 hover:bg-gray-100"
              }`}
            >
              Reject
            </button>
          </div>
          <textarea
            data-testid="review-comment-input"
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            placeholder="Add a comment (optional)"
            className="w-full rounded border border-gray-300 p-2 text-sm focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
            rows={3}
          />
          {submitError && <p className="mt-2 text-xs text-red-600">{submitError}</p>}
          <button
            data-testid="review-submit-btn"
            onClick={handleSubmit}
            disabled={isSubmitting}
            className="mt-2 rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isSubmitting ? "Submitting..." : "Submit Review"}
          </button>
        </div>
      )}

      {canMerge && onMerge && (
        <button
          data-testid="merge-draft-btn"
          onClick={onMerge}
          disabled={isSubmitting}
          className="w-full rounded-lg bg-violet-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-violet-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Merge into Document
        </button>
      )}

      {isLocked && reviews.length === 0 && (
        <p data-testid="review-locked-msg" className="text-xs text-gray-400 italic">
          This draft is {draftStatus} and cannot be reviewed.
        </p>
      )}

      {isAuthor && draftStatus === "pending" && (
        <p data-testid="review-author-msg" className="text-xs text-gray-400 italic">
          You cannot review your own draft. Submit it for review to allow others to approve or reject.
        </p>
      )}
    </div>
  );
}
