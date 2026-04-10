import { describe, it, expect, vi, beforeEach, beforeAll } from "vitest";

vi.mock("next-auth", () => {
  const mockNextAuth = vi.fn((config) => ({
    handlers: { GET: vi.fn(), POST: vi.fn() },
    auth: vi.fn(),
    signIn: vi.fn(),
    signOut: vi.fn(),
  }));
  return { default: mockNextAuth };
});

vi.mock("next-auth/providers/google", () => ({
  default: vi.fn((opts) => ({ id: "google", ...opts })),
}));

vi.mock("next-auth/providers/microsoft-entra-id", () => ({
  default: vi.fn((opts) => ({ id: "microsoft-entra-id", ...opts })),
}));

vi.mock("next-auth/providers/credentials", () => ({
  default: vi.fn((opts) => ({ ...opts })),
}));

describe("app-shell: auth configuration", () => {
  beforeEach(() => {
    vi.resetModules();
  });

  it("exports auth config with Google and Microsoft providers", async () => {
    const config = await import("@/auth/config");
    expect(config.auth).toBeDefined();
    expect(config.handlers).toBeDefined();
    expect(config.signIn).toBeDefined();
    expect(config.signOut).toBeDefined();
  });

  it("includes test-mode credentials provider when AUTH_TEST_MODE is true", async () => {
    vi.stubEnv("AUTH_TEST_MODE", "true");

    const { authConfig } = await import("@/auth/config");
    const providerIds = authConfig.providers.map((p: unknown) => {
      if (typeof p === "function") return "function";
      return (p as { id?: string }).id;
    });
    expect(providerIds).toContain("test-provider");

    vi.unstubAllEnvs();
  });

  it("excludes test provider when AUTH_TEST_MODE is not true", async () => {
    vi.stubEnv("AUTH_TEST_MODE", "false");

    const { authConfig } = await import("@/auth/config");
    const providerIds = authConfig.providers.map((p: unknown) => {
      if (typeof p === "function") return "function";
      return (p as { id?: string }).id;
    });
    expect(providerIds).not.toContain("test-provider");

    vi.unstubAllEnvs();
  });

  it("configures sign-in page path", async () => {
    const { authConfig } = await import("@/auth/config");
    expect(authConfig.pages?.signIn).toBe("/signin");
  });

  it("uses JWT session strategy", async () => {
    const { authConfig } = await import("@/auth/config");
    expect(authConfig.session?.strategy).toBe("jwt");
  });
});

describe("app-shell: backend token exchange", () => {
  beforeEach(() => {
    vi.resetModules();
  });

  it("getBackendToken returns null when no session exists", async () => {
    vi.doMock("@/auth/config", () => ({
      auth: vi.fn().mockResolvedValue(null),
    }));

    const { getBackendToken } = await import("@/lib/api-client");
    const token = await getBackendToken();
    expect(token).toBeNull();
  });

  it("getBackendToken returns null when secret is placeholder", async () => {
    vi.stubEnv("INTERNAL_BACKEND_TOKEN_SECRET", "replace-me");
    vi.doMock("@/auth/config", () => ({
      auth: vi.fn().mockResolvedValue({
        user: { id: "user-1", email: "test@example.com", name: "Test" },
      }),
    }));

    const { getBackendToken } = await import("@/lib/api-client");
    const token = await getBackendToken();
    expect(token).toBeNull();

    vi.unstubAllEnvs();
  });

  it("getBackendToken creates a signed JWT with correct claims", async () => {
    vi.stubEnv("INTERNAL_BACKEND_TOKEN_SECRET", "test-secret-that-is-long-enough-for-hs256-alg");
    vi.stubEnv("INTERNAL_BACKEND_TOKEN_AUDIENCE", "aiweave-api");
    vi.doMock("@/auth/config", () => ({
      auth: vi.fn().mockResolvedValue({
        user: { id: "user-1", email: "test@example.com", name: "Test" },
      }),
    }));

    const { getBackendToken } = await import("@/lib/api-client");
    const token = await getBackendToken();

    expect(token).not.toBeNull();
    expect(typeof token).toBe("string");

    const { jwtVerify } = await import("jose");
    const key = new Uint8Array(Buffer.from("test-secret-that-is-long-enough-for-hs256-alg"));
    const { payload } = await jwtVerify(token!, key, { audience: "aiweave-api" });
    expect(payload.user_id).toBe("user-1");
    expect(payload.email).toBe("test@example.com");

    vi.unstubAllEnvs();
  });

  it("api client exposes fetch method", async () => {
    vi.stubEnv("INTERNAL_BACKEND_TOKEN_SECRET", "test-secret-that-is-long-enough-for-hs256-alg");
    vi.stubEnv("INTERNAL_BACKEND_TOKEN_AUDIENCE", "aiweave-api");
    vi.doMock("@/auth/config", () => ({
      auth: vi.fn().mockResolvedValue({
        user: { id: "user-1", email: "test@example.com", name: "Test" },
      }),
    }));

    const { createApiClient } = await import("@/lib/api-client");
    const client = createApiClient({ baseUrl: "http://localhost:8000" });
    expect(client).toBeDefined();
    expect(typeof client.fetch).toBe("function");

    vi.unstubAllEnvs();
  });

  it("ApiClientError has status and body", async () => {
    const { ApiClientError } = await import("@/lib/api-client");
    const err = new ApiClientError(404, "not found");
    expect(err.status).toBe(404);
    expect(err.body).toBe("not found");
    expect(err.message).toContain("404");
    expect(err).toBeInstanceOf(Error);
  });
});

describe("app-shell: test-mode utilities", () => {
  it("isTestMode returns true when env is set", async () => {
    vi.stubEnv("AUTH_TEST_MODE", "true");
    vi.resetModules();
    const { isTestMode } = await import("@/auth/test-mode");
    expect(isTestMode()).toBe(true);
    vi.unstubAllEnvs();
  });

  it("isTestMode returns false when env is not set", async () => {
    vi.stubEnv("AUTH_TEST_MODE", "false");
    vi.resetModules();
    const { isTestMode } = await import("@/auth/test-mode");
    expect(isTestMode()).toBe(false);
    vi.unstubAllEnvs();
  });

  it("exports test user constants", async () => {
    const { TEST_USER_EMAIL, TEST_USER_NAME } = await import("@/auth/test-mode");
    expect(TEST_USER_EMAIL).toBe("test@example.com");
    expect(TEST_USER_NAME).toBe("Test User");
  });
});

describe("app-shell: env validation", () => {
  it("validateWebEnv returns authTestMode flag", async () => {
    vi.stubEnv("AUTH_TEST_MODE", "true");
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://localhost:8000");
    vi.stubEnv("NEXTAUTH_URL", "http://localhost:3000");
    vi.stubEnv("NEXTAUTH_SECRET", "test-secret");
    vi.stubEnv("AUTH_GOOGLE_CLIENT_ID", "google-id");
    vi.stubEnv("AUTH_GOOGLE_CLIENT_SECRET", "google-secret");
    vi.stubEnv("AUTH_MICROSOFT_CLIENT_ID", "ms-id");
    vi.stubEnv("AUTH_MICROSOFT_CLIENT_SECRET", "ms-secret");

    const { validateWebEnv } = await import("@/lib/env.mjs");
    const result = validateWebEnv();
    expect(result.authTestMode).toBe(true);
    expect(result.apiBaseUrl).toBe("http://localhost:8000");

    vi.unstubAllEnvs();
  });

  it("validateWebEnv throws on missing required keys", async () => {
    const env = {} as Record<string, string | undefined>;
    const { validateWebEnv } = await import("@/lib/env.mjs");
    expect(() => validateWebEnv(env as NodeJS.ProcessEnv)).toThrow("Missing required WEB environment variables");
  });
});

describe("app-shell: route structure", () => {
  it("sign-in page exports a default function component", async () => {
    const mod = await import("@/app/signin/page");
    expect(typeof mod.default).toBe("function");
  });

  it("projects list page exports a default function component", async () => {
    const mod = await import("@/app/projects/page");
    expect(typeof mod.default).toBe("function");
  });

  it("project detail page exports a default function component", async () => {
    const mod = await import("@/app/projects/[projectId]/page");
    expect(typeof mod.default).toBe("function");
  });

  it("draft detail page exports a default function component", async () => {
    const mod = await import("@/app/projects/[projectId]/drafts/[draftId]/page");
    expect(typeof mod.default).toBe("function");
  });
});
