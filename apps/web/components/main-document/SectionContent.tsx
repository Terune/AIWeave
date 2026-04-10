"use client";

import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { createClientApi } from "@/lib/client-api";
import type { Section } from "@/lib/main-document-types";

interface SectionContentProps {
  section: Section | undefined;
  projectId: string;
}

type D2RenderResponse = {
  svg: string;
};

type MarkdownCodeProps = React.ComponentPropsWithoutRef<"code"> & {
  inline?: boolean;
};

const api = createClientApi();
const d2SvgCache = new Map<string, string>();

function D2DiagramBlock({ source }: { source: string }) {
  const [svg, setSvg] = useState<string | null>(() => d2SvgCache.get(source) ?? null);
  const [loading, setLoading] = useState(svg === null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (d2SvgCache.has(source)) {
      setSvg(d2SvgCache.get(source) ?? null);
      setLoading(false);
      setError(null);
      return;
    }

    let cancelled = false;
    setLoading(true);
    setError(null);

    api
      .post<D2RenderResponse>("/api/v1/d2/render", { source })
      .then((result) => {
        if (cancelled) {
          return;
        }
        d2SvgCache.set(source, result.svg);
        setSvg(result.svg);
        setLoading(false);
      })
      .catch((err: unknown) => {
        if (cancelled) {
          return;
        }

        setError(err instanceof Error ? err.message : "Failed to render D2 diagram");
        setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [source]);

  if (loading) {
    return (
      <div data-testid="d2-loading" className="my-3 rounded border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-500">
        Rendering diagram...
      </div>
    );
  }

  if (error || !svg) {
    return (
      <div data-testid="d2-error" className="my-3 rounded border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
        {error ?? "Failed to render D2 diagram"}
      </div>
    );
  }

  return (
    <div data-testid="d2-diagram" className="my-3 overflow-x-auto rounded border border-gray-200 bg-white p-3">
      <div dangerouslySetInnerHTML={{ __html: svg }} />
    </div>
  );
}

function MarkdownCode({ inline, className, children, ...props }: MarkdownCodeProps) {
  const match = /language-(\w+)/.exec(className || "");
  const language = match?.[1]?.toLowerCase();
  const code = String(children ?? "").replace(/\n$/, "");

  if (!inline && language === "d2") {
    return <D2DiagramBlock source={code} />;
  }

  if (inline) {
    return (
      <code className={className} {...props}>
        {children}
      </code>
    );
  }

  return (
    <pre>
      <code className={className} {...props}>
        {children}
      </code>
    </pre>
  );
}

export function SectionContent({ section, projectId }: SectionContentProps) {
  if (!section) {
    return (
      <div data-testid="section-empty" className="py-12 text-center text-gray-400">
        <p>This section has not been created yet.</p>
      </div>
    );
  }

  const version = section.current_version;
  const content = version?.content_markdown ?? "";

  if (!content.trim()) {
    return (
      <div data-testid="section-empty" className="py-12 text-center">
        <p className="text-gray-400">This section is empty.</p>
        <a
          href={`/projects/${projectId}?tab=drafts&section=${section.section_id}`}
          data-testid="create-draft-link"
          className="mt-4 inline-block rounded bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          Create a draft
        </a>
      </div>
    );
  }

  return (
    <div data-testid="section-content" className="relative">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-3 text-xs text-gray-500">
          {version && (
            <>
              <span data-testid="version-number">Version {version.version_number}</span>
              <span>&middot;</span>
              <span data-testid="version-date">
                {new Date(version.created_at).toLocaleString()}
              </span>
            </>
          )}
        </div>
        <div className="flex gap-2">
          <a
            href={`/projects/${projectId}?tab=drafts&section=${section.section_id}`}
            data-testid="edit-section-btn"
            className="rounded border border-gray-300 px-3 py-1 text-sm font-medium text-gray-700 hover:bg-gray-50"
          >
            Edit
          </a>
        </div>
      </div>

      <div data-testid="markdown-content" className="prose prose-sm max-w-none">
        <ReactMarkdown remarkPlugins={[remarkGfm]} components={{ code: MarkdownCode }}>
          {content}
        </ReactMarkdown>
      </div>
    </div>
  );
}
