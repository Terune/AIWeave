"use client";

import { useMemo } from "react";
import type { RevisionHistoryItem } from "@/lib/main-document-types";

interface RevisionTimelineProps {
  history: RevisionHistoryItem[];
}

export function RevisionTimeline({ history }: RevisionTimelineProps) {
  const timelineEntries = useMemo(() => {
    return history.map((item) => ({
      ...item,
      timestamp: item.merged_at ?? new Date().toISOString(),
      label: item.is_revert
        ? `Reverted to v${item.version_number}`
        : `Version ${item.version_number}`,
      mode: item.merge_mode ?? "initial",
    }));
  }, [history]);

  if (timelineEntries.length === 0) {
    return (
      <div data-testid="revision-timeline" className="py-4 text-center text-sm text-gray-400">
        No revisions yet.
      </div>
    );
  }

  return (
    <div data-testid="revision-timeline" className="space-y-0">
      <h3 data-testid="timeline-title" className="mb-3 text-sm font-semibold text-gray-700">
        Revision Timeline
      </h3>
      <ol className="relative border-l border-gray-200">
        {timelineEntries.map((entry) => (
          <li
            key={entry.section_version_id}
            data-testid={`timeline-entry-${entry.version_number}`}
            className="ml-4 pb-4"
          >
            <div
              className={`absolute -left-[5px] mt-1.5 h-2.5 w-2.5 rounded-full border-2 ${
                entry.is_revert
                  ? "border-amber-400 bg-amber-100"
                  : entry.version_number === history[0]?.version_number
                  ? "border-blue-600 bg-blue-100"
                  : "border-gray-300 bg-white"
              }`}
            />
            <div className="ml-4">
              <p className="text-sm font-medium text-gray-700">{entry.label}</p>
              <p className="text-xs text-gray-400">
                {new Date(entry.timestamp).toLocaleString()}
              </p>
              {entry.merge_mode && (
                <span className="mt-1 inline-block rounded bg-gray-100 px-1.5 py-0.5 text-xs text-gray-500">
                  {entry.mode}
                </span>
              )}
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
