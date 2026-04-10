"use client";

import { useMemo } from "react";

interface DiffViewerProps {
  diffMarkdown: string | null;
  loading: boolean;
  error: string | null;
}

export function DiffViewer({ diffMarkdown, loading, error }: DiffViewerProps) {
  const lines = useMemo(() => {
    if (!diffMarkdown) return [];
    return diffMarkdown.split("\n");
  }, [diffMarkdown]);

  if (!diffMarkdown && !loading && !error) {
    return null;
  }

  if (loading) {
    return (
      <div data-testid="diff-loading" className="rounded border border-gray-200 p-4 text-center text-sm text-gray-400">
        Loading diff...
      </div>
    );
  }

  if (error) {
    return (
      <div data-testid="diff-error" className="rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
        {error}
      </div>
    );
  }

  return (
    <div data-testid="diff-viewer" className="rounded border border-gray-200">
      <div className="border-b border-gray-200 bg-gray-50 px-4 py-2">
        <h3 data-testid="diff-title" className="text-sm font-semibold text-gray-700">
          Version Comparison
        </h3>
      </div>
      <div data-testid="diff-content" className="overflow-x-auto p-0">
        <table className="w-full border-collapse font-mono text-sm">
          <tbody>
            {lines.map((line, idx) => {
              let bgClass = "";
              let textPrefix = " ";
              if (line.startsWith("+++") || line.startsWith("---")) {
                bgClass = "bg-gray-100 font-bold";
              } else if (line.startsWith("@@")) {
                bgClass = "bg-blue-50 text-blue-700";
              } else if (line.startsWith("+")) {
                bgClass = "bg-green-50 text-green-800";
                textPrefix = "+";
              } else if (line.startsWith("-")) {
                bgClass = "bg-red-50 text-red-800";
                textPrefix = "-";
              }

              return (
                <tr key={idx} className={bgClass}>
                  <td className="w-8 select-none px-2 py-0.5 text-right text-gray-300">
                    {idx + 1}
                  </td>
                  <td className="whitespace-pre px-2 py-0.5">
                    {line}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
