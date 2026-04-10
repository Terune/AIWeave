"use client";

import { useState, useCallback } from "react";
import { createClientApi, ClientApiError } from "@/lib/client-api";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface Citation {
  source_id: string;
  chunk_id: string;
  excerpt: string;
  source_title: string;
}

export interface AskAIResponse {
  answer: string;
  citations: Citation[];
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  createdAt: number;
}

export interface AISettings {
  top_k: number;
  score_threshold: number;
  model: string;
}

// ---------------------------------------------------------------------------
// useAskAI – send a question, receive an answer with citations
// ---------------------------------------------------------------------------

export function useAskAI(projectId: string) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const ask = useCallback(
    async (question: string): Promise<AskAIResponse | null> => {
      setLoading(true);
      setError(null);

      try {
        const api = createClientApi();
        const result = await api.fetch<AskAIResponse>(
          `/api/v1/projects/${projectId}/ask-ai`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ question }),
          },
        );
        return result;
      } catch (err) {
        const message =
          err instanceof ClientApiError
            ? `Request failed (${err.status})`
            : err instanceof Error
              ? err.message
              : "Something went wrong";
        setError(message);
        return null;
      } finally {
        setLoading(false);
      }
    },
    [projectId],
  );

  return { ask, loading, error };
}

// ---------------------------------------------------------------------------
// useAISettings – get / update per-project AI configuration
// ---------------------------------------------------------------------------

export function useAISettings(projectId: string) {
  const [settings, setSettings] = useState<AISettings>({
    top_k: 5,
    score_threshold: 0.5,
    model: "default",
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchSettings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const api = createClientApi();
      const data = await api.fetch<AISettings>(
        `/api/v1/projects/${projectId}/ai-settings`,
      );
      setSettings(data);
    } catch (err) {
      const message =
        err instanceof ClientApiError
          ? `Failed to load settings (${err.status})`
          : err instanceof Error
            ? err.message
            : "Could not load settings";
      setError(message);
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  const updateSettings = useCallback(
    async (patch: Partial<AISettings>) => {
      setLoading(true);
      setError(null);
      try {
        const api = createClientApi();
        const updated = await api.fetch<AISettings>(
          `/api/v1/projects/${projectId}/ai-settings`,
          {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(patch),
          },
        );
        setSettings(updated);
        return updated;
      } catch (err) {
        const message =
          err instanceof ClientApiError
            ? `Failed to update settings (${err.status})`
            : err instanceof Error
              ? err.message
              : "Could not update settings";
        setError(message);
        return null;
      } finally {
        setLoading(false);
      }
    },
    [projectId],
  );

  return { settings, loading, error, fetchSettings, updateSettings };
}

// ---------------------------------------------------------------------------
// useChatHistory – persist chat threads in localStorage
// ---------------------------------------------------------------------------

const STORAGE_KEY_PREFIX = "aiweave:chat:";

function storageKey(projectId: string) {
  return `${STORAGE_KEY_PREFIX}${projectId}`;
}

export function useChatHistory(projectId: string) {
  const [messages, setMessages] = useState<ChatMessage[]>(() => {
    if (typeof window === "undefined") return [];
    try {
      const raw = localStorage.getItem(storageKey(projectId));
      return raw ? (JSON.parse(raw) as ChatMessage[]) : [];
    } catch {
      return [];
    }
  });

  const persist = (next: ChatMessage[]) => {
    setMessages(next);
    try {
      localStorage.setItem(storageKey(projectId), JSON.stringify(next));
    } catch {
      // localStorage full or unavailable – silently degrade
    }
  };

  const addUserMessage = (content: string) => {
    const msg: ChatMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content,
      createdAt: Date.now(),
    };
    persist([...messages, msg]);
    return msg;
  };

  const addAssistantMessage = (content: string, citations: Citation[]) => {
    const msg: ChatMessage = {
      id: crypto.randomUUID(),
      role: "assistant",
      content,
      citations,
      createdAt: Date.now(),
    };
    persist([...messages, msg]);
    return msg;
  };

  const addAssistantPlaceholder = (): string => {
    const id = crypto.randomUUID();
    const msg: ChatMessage = {
      id,
      role: "assistant",
      content: "",
      citations: [],
      createdAt: Date.now(),
    };
    persist([...messages, msg]);
    return id;
  };

  const updateAssistantMessage = (
    id: string,
    content: string,
    citations: Citation[],
  ) => {
    const next = messages.map((m) =>
      m.id === id ? { ...m, content, citations } : m,
    );
    persist(next);
  };

  const clearHistory = () => {
    persist([]);
  };

  return {
    messages,
    setMessages,
    addUserMessage,
    addAssistantMessage,
    addAssistantPlaceholder,
    updateAssistantMessage,
    clearHistory,
  };
}
