"use client";

import { useEffect } from "react";

export default function ProjectError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8">
      <div className="rounded-lg border border-red-200 bg-red-50 p-6">
        <h2 className="mb-2 text-lg font-semibold text-red-800">
          프로젝트를 불러오는 중 오류가 발생했습니다
        </h2>
        <p className="mb-4 text-sm text-red-600">
          {error.message || "알 수 없는 오류가 발생했습니다"}
        </p>
        <button
          onClick={reset}
          className="rounded bg-red-600 px-4 py-2 text-sm text-white hover:bg-red-700"
        >
          다시 시도
        </button>
      </div>
    </div>
  );
}
