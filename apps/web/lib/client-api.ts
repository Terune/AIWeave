"use client";

import { getSession } from "next-auth/react";

export type ClientApiOptions = {
  baseUrl?: string;
};

export class ClientApiError extends Error {
  constructor(
    public status: number,
    public body: string,
  ) {
    super(`Client API error ${status}: ${body}`);
    this.name = "ClientApiError";
  }
}

export function createClientApi(options: ClientApiOptions = {}) {
  const baseUrl = options.baseUrl || process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

  return {
    async fetch<T>(path: string, init?: RequestInit): Promise<T> {
      const session = await getSession();
      const headers = new Headers(init?.headers);

      if (session?.user) {
        headers.set("X-User-Id", session.user.id);
        headers.set("X-User-Email", session.user.email);
      }

      const response = await fetch(`${baseUrl}${path}`, { ...init, headers });
      if (!response.ok) {
        throw new ClientApiError(response.status, await response.text());
      }
      return response.json() as Promise<T>;
    },

    async post<T>(path: string, body: unknown): Promise<T> {
      return this.fetch<T>(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
    },
  };
}
