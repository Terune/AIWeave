import type { Draft } from "@/lib/types/draft";
import { DraftStatusBadge } from "./DraftStatusBadge";
import { DRAFT_SECTIONS } from "@/lib/types/draft";

interface DraftCardProps {
  draft: Draft;
}

function formatRelativeTime(dateStr: string): string {
  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMin = Math.floor(diffMs / 60000);
  if (diffMin < 1) return "just now";
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHrs = Math.floor(diffMin / 60);
  if (diffHrs < 24) return `${diffHrs}h ago`;
  const diffDays = Math.floor(diffHrs / 24);
  if (diffDays < 30) return `${diffDays}d ago`;
  return date.toLocaleDateString();
}

export function DraftCard({ draft }: DraftCardProps) {
  const sectionLabel = DRAFT_SECTIONS.find((s) => s.value === draft.section)?.label ?? draft.section;
  const excerpt = draft.content.length > 160 ? draft.content.slice(0, 160) + "..." : draft.content;

  return (
    <a
      href={`/projects/${draft.project_id}/drafts/${draft.id}`}
      data-testid={`draft-card-${draft.id}`}
      className="block rounded-lg border border-gray-200 bg-white p-4 transition-colors hover:border-gray-300 hover:bg-gray-50"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <h3
              data-testid={`draft-card-title-${draft.id}`}
              className="truncate text-sm font-semibold text-gray-900"
            >
              {draft.title}
            </h3>
            <DraftStatusBadge status={draft.status} />
          </div>
          <div className="mt-1 flex items-center gap-2 text-xs text-gray-400">
            <span data-testid={`draft-card-section-${draft.id}`}>{sectionLabel}</span>
            <span aria-hidden="true">&middot;</span>
            <span data-testid={`draft-card-author-${draft.id}`}>
              {draft.author_name ?? draft.author_id}
            </span>
            <span aria-hidden="true">&middot;</span>
            <span data-testid={`draft-card-time-${draft.id}`}>
              {formatRelativeTime(draft.updated_at)}
            </span>
          </div>
          <p data-testid={`draft-card-excerpt-${draft.id}`} className="mt-2 text-sm text-gray-500 line-clamp-2">
            {excerpt}
          </p>
        </div>
        <div className="flex flex-shrink-0 items-center gap-1 text-xs text-gray-400">
          {draft.citations.length > 0 && (
            <span data-testid={`draft-card-citations-${draft.id}`} className="rounded bg-gray-100 px-1.5 py-0.5">
              {draft.citations.length} cit.
            </span>
          )}
          {draft.reviews.length > 0 && (
            <span data-testid={`draft-card-reviews-${draft.id}`} className="rounded bg-gray-100 px-1.5 py-0.5">
              {draft.reviews.length} rev.
            </span>
          )}
        </div>
      </div>
    </a>
  );
}
