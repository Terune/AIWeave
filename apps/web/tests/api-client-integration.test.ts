import { describe, it, expect, vi, beforeEach } from "vitest";
import { SignJWT } from "jose";

describe("app-shell: server API client fetch integration", () => {
  beforeEach(() => {
    vi.resetModules();
  });

  it("api client sends Authorization header with Bearer token", async () => {
    const secret = "integration-test-secret-long-enough-for-hs256-algorithm";
    vi.stubEnv("INTERNAL_BACKEND_TOKEN_SECRET", secret);
    vi.stubEnv("INTERNAL_BACKEND_TOKEN_AUDIENCE", "aiweave-api");

    vi.doMock("@/auth/config", () => ({
      auth: vi.fn().mockResolvedValue({
        user: { id: "user-99", email: "carol@example.com", name: "Carol" },
      }),
    }));

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(() => {
      return Promise.resolve(new Response(JSON.stringify([{ id: "p1", title: "Test" }]), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }));
    });

    const { createApiClient } = await import("@/lib/api-client");
    const client = createApiClient({ baseUrl: "http://localhost:8000" });
    const result = await client.fetch<{ id: string; title: string }[]>("/api/v1/projects");

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(url).toBe("http://localhost:8000/api/v1/projects");

    const headers = new Headers(init?.headers);
    const authHeader = headers.get("Authorization");
    expect(authHeader).not.toBeNull();
    expect(authHeader!.startsWith("Bearer ")).toBe(true);

    const token = authHeader!.replace("Bearer ", "");
    const key = new Uint8Array(Buffer.from(secret));
    const { jwtVerify } = await import("jose");
    const { payload } = await jwtVerify(token, key, { audience: "aiweave-api" });
    expect(payload.user_id).toBe("user-99");
    expect(payload.email).toBe("carol@example.com");

    expect(result).toEqual([{ id: "p1", title: "Test" }]);

    fetchSpy.mockRestore();
    vi.unstubAllEnvs();
  });

  it("api client throws ApiClientError on server error", async () => {
    vi.stubEnv("INTERNAL_BACKEND_TOKEN_SECRET", "test-secret-that-is-long-enough-for-hs256-alg");
    vi.doMock("@/auth/config", () => ({
      auth: vi.fn().mockResolvedValue({
        user: { id: "user-99", email: "carol@example.com", name: "Carol" },
      }),
    }));

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(() => {
      return Promise.resolve(new Response("internal server error", { status: 500 }));
    });

    const mod = await import("@/lib/api-client");
    const client = mod.createApiClient({ baseUrl: "http://localhost:8000" });

    await expect(client.fetch("/api/v1/projects")).rejects.toThrow("API error 500");

    try {
      await client.fetch("/api/v1/projects");
    } catch (err: any) {
      expect(err.status).toBe(500);
      expect(err.body).toBe("internal server error");
    }

    fetchSpy.mockRestore();
    vi.unstubAllEnvs();
  });

  it("api client sends request without auth header when no session", async () => {
    vi.doMock("@/auth/config", () => ({
      auth: vi.fn().mockResolvedValue(null),
    }));

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(() => {
      return Promise.resolve(new Response(JSON.stringify([]), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }));
    });

    const { createApiClient } = await import("@/lib/api-client");
    const client = createApiClient({ baseUrl: "http://localhost:8000" });
    await client.fetch("/api/v1/projects");

    const [, init] = fetchSpy.mock.calls[0];
    const headers = new Headers(init?.headers);
    expect(headers.get("Authorization")).toBeNull();

    fetchSpy.mockRestore();
  });
});

describe("app-shell: backend token claims validation", () => {
  beforeEach(() => {
    vi.resetModules();
  });

  it("token has correct expiration time (15m)", async () => {
    const secret = "exp-test-secret-long-enough-for-hs256-algorithm!";
    vi.stubEnv("INTERNAL_BACKEND_TOKEN_SECRET", secret);
    vi.stubEnv("INTERNAL_BACKEND_TOKEN_AUDIENCE", "aiweave-api");
    vi.stubEnv("AUTH_TEST_MODE", "false");

    vi.doMock("@/auth/config", () => ({
      auth: vi.fn().mockResolvedValue({
        user: { id: "user-1", email: "test@example.com", name: "Test" },
      }),
    }));

    const { getBackendToken } = await import("@/lib/api-client");
    const token = await getBackendToken();
    expect(token).not.toBeNull();

    const { jwtVerify } = await import("jose");
    const key = new Uint8Array(Buffer.from(secret));
    const { payload } = await jwtVerify(token!, key, { audience: "aiweave-api" });

    expect(payload.exp).toBeDefined();
    expect(payload.iat).toBeDefined();
    const diff = payload.exp! - payload.iat!;
    expect(diff).toBe(15 * 60);

    vi.unstubAllEnvs();
  });

  it("token uses HS256 algorithm", async () => {
    const secret = "alg-test-secret-long-enough-for-hs256-algorithm!!";
    vi.stubEnv("INTERNAL_BACKEND_TOKEN_SECRET", secret);
    vi.stubEnv("INTERNAL_BACKEND_TOKEN_AUDIENCE", "aiweave-api");

    vi.doMock("@/auth/config", () => ({
      auth: vi.fn().mockResolvedValue({
        user: { id: "user-1", email: "test@example.com", name: "Test" },
      }),
    }));

    const { getBackendToken } = await import("@/lib/api-client");
    const token = await getBackendToken();
    expect(token).not.toBeNull();

    const parts = token!.split(".");
    const header = JSON.parse(atob(parts[0]));
    expect(header.alg).toBe("HS256");

    vi.unstubAllEnvs();
  });
});
