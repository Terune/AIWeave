import type { DraftStatus } from "@/lib/types/draft";
import { DRAFT_STATUSES } from "@/lib/types/draft";

const statusStyles: Record<DraftStatus, string> = {
  pending: "bg-amber-50 text-amber-700 border border-amber-200",
  approved: "bg-emerald-50 text-emerald-700 border border-emerald-200",
  rejected: "bg-red-50 text-red-700 border border-red-200",
  stale: "bg-gray-100 text-gray-600 border border-gray-200",
  merged: "bg-violet-50 text-violet-700 border border-violet-200",
};

interface DraftStatusBadgeProps {
  status: DraftStatus;
}

export function DraftStatusBadge({ status }: DraftStatusBadgeProps) {
  const label = DRAFT_STATUSES.find((s) => s.value === status)?.label ?? status;
  return (
    <span
      data-testid={`draft-status-${status}`}
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${statusStyles[status]}`}
    >
      {label}
    </span>
  );
}
