"use client";

import { useCallback, useEffect, useState } from "react";
import {
  useAskAI,
  useAISettings,
  useChatHistory,
} from "@/hooks/useAskAI";
import { ChatContainer } from "@/components/ask-ai/ChatContainer";
import { ChatMessage } from "@/components/ask-ai/ChatMessage";
import { ChatInput } from "@/components/ask-ai/ChatInput";
import { AISettingsPanel } from "@/components/ask-ai/AISettingsPanel";

export default function AskAIPage({
  params,
}: {
  params: { projectId: string };
}) {
  const { messages, addUserMessage, addAssistantPlaceholder, updateAssistantMessage } =
    useChatHistory(params.projectId);
  const { ask, loading: asking, error: askError } = useAskAI(params.projectId);
  const {
    settings,
    loading: settingsLoading,
    error: settingsError,
    fetchSettings,
    updateSettings,
  } = useAISettings(params.projectId);

  const [streamingId, setStreamingId] = useState<string | null>(null);

  useEffect(() => {
    fetchSettings();
  }, [fetchSettings]);

  const handleSend = useCallback(
    async (question: string) => {
      addUserMessage(question);

      const placeholderId = addAssistantPlaceholder();
      setStreamingId(placeholderId);

      const result = await ask(question);

      if (result) {
        updateAssistantMessage(placeholderId, result.answer, result.citations);
      } else {
        updateAssistantMessage(
          placeholderId,
          askError ?? "Sorry, something went wrong. Please try again.",
          [],
        );
      }

      setStreamingId(null);
    },
    [ask, askError, addUserMessage, addAssistantPlaceholder, updateAssistantMessage],
  );

  const isStreaming = streamingId !== null;

  return (
    <div
      data-testid="ask-ai-page"
      className="flex h-[calc(100vh-12rem)] flex-col overflow-hidden rounded-lg border border-gray-200 bg-gray-50"
    >
      <AISettingsPanel
        settings={settings}
        loading={settingsLoading}
        error={settingsError}
        onUpdate={updateSettings}
      />

      <ChatContainer>
        {messages.length === 0 && (
          <div data-testid="chat-empty-state" className="py-20 text-center">
            <p className="text-lg font-medium text-gray-400">
              Ask anything about your research sources
            </p>
            <p className="mt-2 text-sm text-gray-300">
              Your questions and citations will appear here
            </p>
          </div>
        )}

        {messages.map((msg) => (
          <ChatMessage
            key={msg.id}
            role={msg.role}
            content={msg.content}
            citations={msg.citations}
            loading={msg.id === streamingId && !msg.content}
          />
        ))}

        {askError && messages.length === 0 && (
          <div
            data-testid="chat-error"
            className="mx-auto max-w-md rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-center text-sm text-red-700"
          >
            {askError}
          </div>
        )}
      </ChatContainer>

      <ChatInput onSubmit={handleSend} disabled={asking || isStreaming} />
    </div>
  );
}
