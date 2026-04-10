"use client";

import { useState } from "react";
import type { AISettings } from "@/hooks/useAskAI";

interface AISettingsPanelProps {
  settings: AISettings;
  loading: boolean;
  error: string | null;
  onUpdate: (patch: Partial<AISettings>) => void;
}

export function AISettingsPanel({
  settings,
  loading,
  error,
  onUpdate,
}: AISettingsPanelProps) {
  const [open, setOpen] = useState(false);

  return (
    <div data-testid="ai-settings-panel" className="border-b border-gray-200 bg-white">
      <button
        data-testid="ai-settings-toggle"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-4 py-2 text-sm text-gray-600 hover:text-gray-900"
      >
        <span className="font-medium">AI Settings</span>
        <svg
          className={`h-4 w-4 transition-transform ${open ? "rotate-180" : ""}`}
          fill="none"
          viewBox="0 0 24 24"
          stroke="currentColor"
          strokeWidth={2}
        >
          <path strokeLinecap="round" strokeLinejoin="round" d="M19 9l-7 7-7-7" />
        </svg>
      </button>

      {open && (
        <div className="mx-auto max-w-3xl space-y-4 px-4 pb-4">
          <div className="grid grid-cols-3 gap-4">
            <label className="block">
              <span className="text-xs font-medium text-gray-500">Top K</span>
              <input
                data-testid="ai-setting-top-k"
                type="number"
                min={1}
                max={50}
                value={settings.top_k}
                onChange={(e) =>
                  onUpdate({ top_k: Number(e.target.value) })
                }
                disabled={loading}
                className="mt-1 block w-full rounded border border-gray-300 px-2 py-1.5 text-sm text-gray-900 disabled:opacity-50"
              />
            </label>

            <label className="block">
              <span className="text-xs font-medium text-gray-500">
                Score Threshold
              </span>
              <input
                data-testid="ai-setting-score-threshold"
                type="number"
                min={0}
                max={1}
                step={0.05}
                value={settings.score_threshold}
                onChange={(e) =>
                  onUpdate({ score_threshold: Number(e.target.value) })
                }
                disabled={loading}
                className="mt-1 block w-full rounded border border-gray-300 px-2 py-1.5 text-sm text-gray-900 disabled:opacity-50"
              />
            </label>

            <label className="block">
              <span className="text-xs font-medium text-gray-500">Model</span>
              <select
                data-testid="ai-setting-model"
                value={settings.model}
                onChange={(e) => onUpdate({ model: e.target.value })}
                disabled={loading}
                className="mt-1 block w-full rounded border border-gray-300 px-2 py-1.5 text-sm text-gray-900 disabled:opacity-50"
              >
                <option value="default">Default</option>
                <option value="gpt-4o">GPT-4o</option>
                <option value="gpt-4o-mini">GPT-4o Mini</option>
                <option value="claude-3-5-sonnet">Claude 3.5 Sonnet</option>
              </select>
            </label>
          </div>

          {error && (
            <p data-testid="ai-settings-error" className="text-xs text-red-600">
              {error}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
