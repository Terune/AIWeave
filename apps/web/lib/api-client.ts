import { SignJWT } from "jose";
import { auth } from "@/auth/config";

async function getBackendToken(): Promise<string | null> {
  const session = await auth();
  if (!session?.user) return null;

  const secret = process.env.INTERNAL_BACKEND_TOKEN_SECRET;
  const audience = process.env.INTERNAL_BACKEND_TOKEN_AUDIENCE || "aiweave-api";

  if (!secret || secret === "replace-me") {
    return null;
  }

  const key = new Uint8Array(Buffer.from(secret));

  return new SignJWT({
    user_id: session.user.id,
    email: session.user.email,
  })
    .setProtectedHeader({ alg: "HS256" })
    .setAudience(audience)
    .setIssuedAt()
    .setExpirationTime("15m")
    .sign(key);
}

export type ApiClientOptions = {
  baseUrl?: string;
};

export function createApiClient(options: ApiClientOptions = {}) {
  const baseUrl = options.baseUrl || process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

  return {
    async fetch<T>(path: string, init?: RequestInit): Promise<T> {
      const token = await getBackendToken();
      const headers = new Headers(init?.headers);
      if (token) {
        headers.set("Authorization", `Bearer ${token}`);
      }
      const response = await fetch(`${baseUrl}${path}`, { ...init, headers });
      if (!response.ok) {
        throw new ApiClientError(response.status, await response.text());
      }
      return response.json() as Promise<T>;
    },
  };
}

export class ApiClientError extends Error {
  constructor(
    public status: number,
    public body: string,
  ) {
    super(`API error ${status}: ${body}`);
    this.name = "ApiClientError";
  }
}

export { getBackendToken };
