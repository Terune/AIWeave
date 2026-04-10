"use client";

import { useCallback, useRef, useState } from "react";
import type { UploadProgress } from "@/hooks/useSources";

const ACCEPTED_TYPES = [
  "application/pdf",
  "text/markdown",
  "text/x-markdown",
  "text/plain",
];

const ACCEPTED_EXTENSIONS = ".pdf,.md,.txt,.markdown";

export function FileUploader({
  uploads,
  onUpload,
  disabled,
}: {
  uploads: UploadProgress[];
  onUpload: (files: File[]) => void;
  disabled?: boolean;
}) {
  const [isDragging, setIsDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const dragCountRef = useRef(0);

  const handleFiles = useCallback(
    (files: FileList | null) => {
      if (!files) return;
      const accepted = Array.from(files).filter((f) =>
        ACCEPTED_TYPES.includes(f.type),
      );
      if (accepted.length > 0) {
        onUpload(accepted);
      }
    },
    [onUpload],
  );

  const handleDragEnter = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    dragCountRef.current += 1;
    if (dragCountRef.current === 1) {
      setIsDragging(true);
    }
  }, []);

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    dragCountRef.current -= 1;
    if (dragCountRef.current === 0) {
      setIsDragging(false);
    }
  }, []);

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
  }, []);

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      e.stopPropagation();
      dragCountRef.current = 0;
      setIsDragging(false);
      handleFiles(e.dataTransfer.files);
    },
    [handleFiles],
  );

  const handleClick = useCallback(() => {
    inputRef.current?.click();
  }, []);

  const handleChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      handleFiles(e.target.files);
      if (inputRef.current) {
        inputRef.current.value = "";
      }
    },
    [handleFiles],
  );

  const hasActiveUploads = uploads.some((u) => u.status === "uploading");

  return (
    <div>
      <div
        data-testid="file-drop-zone"
        role="button"
        tabIndex={0}
        onClick={disabled ? undefined : handleClick}
        onKeyDown={
          disabled
            ? undefined
            : (e) => {
                if (e.key === "Enter" || e.key === " ") handleClick();
              }
        }
        onDragEnter={disabled ? undefined : handleDragEnter}
        onDragLeave={disabled ? undefined : handleDragLeave}
        onDragOver={disabled ? undefined : handleDragOver}
        onDrop={disabled ? undefined : handleDrop}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed p-8 transition-colors ${
          disabled
            ? "cursor-not-allowed border-gray-200 bg-gray-50 opacity-50"
            : isDragging
              ? "border-blue-500 bg-blue-50"
              : "border-gray-300 bg-white hover:border-gray-400 hover:bg-gray-50"
        }`}
      >
        <svg
          className={`mb-3 h-8 w-8 ${isDragging ? "text-blue-500" : "text-gray-400"}`}
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={1.5}
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5"
          />
        </svg>
        <p className="text-sm font-medium text-gray-700">
          {isDragging ? "Drop files here" : "Drop files here or click to upload"}
        </p>
        <p className="mt-1 text-xs text-gray-400">
          PDF, Markdown, or plain text
        </p>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept={ACCEPTED_EXTENSIONS}
          onChange={handleChange}
          className="hidden"
          disabled={disabled}
        />
      </div>

      {uploads.length > 0 && (
        <div data-testid="upload-progress-list" className="mt-3 space-y-2">
          {uploads.map((u, i) => (
            <div key={`${u.fileName}-${i}`} className="flex items-center gap-3">
              <div className="flex-1">
                <div className="flex items-center justify-between">
                  <span className="truncate text-sm text-gray-700">
                    {u.fileName}
                  </span>
                  <span
                    data-testid={`upload-status-${i}`}
                    className="ml-2 text-xs text-gray-500"
                  >
                    {u.status === "uploading" && `${u.progress}%`}
                    {u.status === "success" && "Done"}
                    {u.status === "error" && u.error}
                  </span>
                </div>
                {u.status === "uploading" && (
                  <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-gray-100">
                    <div
                      data-testid={`upload-progress-bar-${i}`}
                      className="h-full rounded-full bg-blue-500 transition-all duration-300"
                      style={{ width: `${u.progress}%` }}
                    />
                  </div>
                )}
                {u.status === "success" && (
                  <div className="mt-1 h-1.5 w-full rounded-full bg-green-200" />
                )}
                {u.status === "error" && (
                  <div className="mt-1 h-1.5 w-full rounded-full bg-red-200" />
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
