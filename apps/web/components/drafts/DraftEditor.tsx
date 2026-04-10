"use client";

import { useState } from "react";

interface DraftEditorProps {
  value: string;
  onChange: (value: string) => void;
  readOnly?: boolean;
}

function renderMarkdown(text: string): string {
  let html = text
    // Code blocks (must come before inline code)
    .replace(/```(\w*)\n([\s\S]*?)```/g, '<pre><code class="language-$1">$2</code></pre>')
    // Inline code
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    // Headers
    .replace(/^### (.+)$/gm, "<h3>$1</h3>")
    .replace(/^## (.+)$/gm, "<h2>$1</h2>")
    .replace(/^# (.+)$/gm, "<h1>$1</h1>")
    // Bold
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    // Italic
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    // Blockquote
    .replace(/^> (.+)$/gm, "<blockquote>$1</blockquote>")
    // Links
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2">$1</a>')
    // Unordered list items
    .replace(/^[-*] (.+)$/gm, "<li>$1</li>")
    // Ordered list items
    .replace(/^\d+\. (.+)$/gm, "<li>$1</li>");

  // Wrap consecutive li elements in ul
  html = html.replace(/(<li>[\s\S]*?<\/li>)(?:\n?<(?:li)>)/g, "$1\n<li>");
  html = html.replace(/((?:<li>[\s\S]*?<\/li>\n?)+)/g, "<ul>$1</ul>");

  // Paragraphs: wrap remaining lines that aren't already wrapped
  html = html
    .split("\n\n")
    .map((block) => {
      const trimmed = block.trim();
      if (!trimmed) return "";
      if (
        trimmed.startsWith("<h") ||
        trimmed.startsWith("<ul") ||
        trimmed.startsWith("<ol") ||
        trimmed.startsWith("<pre") ||
        trimmed.startsWith("<blockquote")
      ) {
        return trimmed;
      }
      return `<p>${trimmed.replace(/\n/g, "<br />")}</p>`;
    })
    .join("\n");

  return html;
}

type EditorMode = "edit" | "preview";

export function DraftEditor({ value, onChange, readOnly = false }: DraftEditorProps) {
  const [mode, setMode] = useState<EditorMode>("edit");

  return (
    <div data-testid="draft-editor" className="rounded-lg border border-gray-200 bg-white">
      {!readOnly && (
        <div className="flex border-b border-gray-200">
          <button
            data-testid="editor-mode-edit"
            onClick={() => setMode("edit")}
            className={`px-4 py-2 text-sm font-medium transition-colors ${
              mode === "edit"
                ? "border-b-2 border-blue-600 text-blue-600"
                : "text-gray-500 hover:text-gray-700"
            }`}
          >
            Edit
          </button>
          <button
            data-testid="editor-mode-preview"
            onClick={() => setMode("preview")}
            className={`px-4 py-2 text-sm font-medium transition-colors ${
              mode === "preview"
                ? "border-b-2 border-blue-600 text-blue-600"
                : "text-gray-500 hover:text-gray-700"
            }`}
          >
            Preview
          </button>
        </div>
      )}
      {mode === "edit" && !readOnly ? (
        <textarea
          data-testid="draft-editor-textarea"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          className="w-full min-h-[400px] resize-y p-4 font-mono text-sm text-gray-800 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-inset"
          placeholder="Write your draft content in markdown..."
        />
      ) : (
        <div
          data-testid="draft-editor-preview"
          className="markdown-preview min-h-[400px] p-4"
          dangerouslySetInnerHTML={{ __html: renderMarkdown(value) || '<p class="text-gray-400 italic">No content yet.</p>' }}
        />
      )}
    </div>
  );
}
