"use client";

import { useState } from "react";
import { getSession } from "next-auth/react";

type ExportFormat = "markdown" | "pdf";

interface ExportButtonProps {
  projectId: string;
  draftId?: string;
}

function parseFilename(contentDisposition: string | null, fallback: string): string {
  if (!contentDisposition) {
    return fallback;
  }

  const match = contentDisposition.match(/filename="?([^";]+)"?/i);
  return match?.[1] ?? fallback;
}

export function ExportButton({ projectId, draftId }: ExportButtonProps) {
  const [error, setError] = useState<string | null>(null);
  const [downloadingFormat, setDownloadingFormat] = useState<ExportFormat | null>(null);

  const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

  async function download(format: ExportFormat): Promise<void> {
    setError(null);
    setDownloadingFormat(format);

    try {
      const session = await getSession();
      const headers = new Headers();

      if (session?.user) {
        headers.set("X-User-Id", session.user.id);
        headers.set("X-User-Email", session.user.email);
      }

      const path = draftId
        ? `/api/v1/drafts/${draftId}/export?format=${format}`
        : `/api/v1/projects/${projectId}/export?format=${format}`;

      const response = await fetch(`${baseUrl}${path}`, { method: "GET", headers });
      if (!response.ok) {
        let message = `Export failed (${response.status})`;
        try {
          const payload = await response.json();
          if (payload?.detail && typeof payload.detail === "string") {
            message = payload.detail;
          }
        } catch {
          const fallbackText = await response.text();
          if (fallbackText) {
            message = fallbackText;
          }
        }

        throw new Error(message);
      }

      const blob = await response.blob();
      const defaultFilename = draftId ? `draft-${draftId}.md` : `project-${projectId}.md`;
      const filename = parseFilename(response.headers.get("Content-Disposition"), defaultFilename);

      const objectUrl = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = objectUrl;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(objectUrl);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to export document");
    } finally {
      setDownloadingFormat(null);
    }
  }

  return (
    <div className="flex flex-col items-end gap-2">
      <div className="flex gap-2">
        <button
          type="button"
          data-testid="export-markdown-button"
          disabled={downloadingFormat !== null}
          onClick={() => download("markdown")}
          className="rounded-md border border-gray-300 px-3 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {downloadingFormat === "markdown" ? "Exporting..." : "Export .md"}
        </button>
        {!draftId && (
          <button
            type="button"
            data-testid="export-pdf-button"
            disabled={downloadingFormat !== null}
            onClick={() => download("pdf")}
            className="rounded-md border border-gray-300 px-3 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {downloadingFormat === "pdf" ? "Exporting..." : "Export .pdf"}
          </button>
        )}
      </div>
      {error && (
        <p data-testid="export-error" className="max-w-sm text-right text-xs text-red-600">
          {error}
        </p>
      )}
    </div>
  );
}
