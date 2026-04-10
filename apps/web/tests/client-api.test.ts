import { describe, it, expect, vi, beforeEach } from "vitest";

vi.mock("next-auth/react", () => ({
  getSession: vi.fn(),
  SessionProvider: ({ children }: { children: React.ReactNode }) => children,
}));

describe("app-shell: client API utility", () => {
  beforeEach(() => {
    vi.resetModules();
  });

  it("createClientApi returns an object with a fetch method", async () => {
    const { createClientApi } = await import("@/lib/client-api");
    const api = createClientApi();
    expect(api).toBeDefined();
    expect(typeof api.fetch).toBe("function");
  });

  it("fetch includes user identity headers when session exists", async () => {
    const { getSession } = await import("next-auth/react");
    (getSession as ReturnType<typeof vi.fn>).mockResolvedValue({
      user: { id: "user-1", email: "alice@example.com", name: "Alice" },
    });

    const { createClientApi } = await import("@/lib/client-api");
    const api = createClientApi({ baseUrl: "http://localhost:8000" });

    const mockResponse = new Response(JSON.stringify({ ok: true }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockResponse);

    await api.fetch("/api/v1/projects");

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [url, init] = fetchSpy.mock.calls[0];
    expect(url).toBe("http://localhost:8000/api/v1/projects");
    const headers = new Headers(init?.headers);
    expect(headers.get("X-User-Id")).toBe("user-1");
    expect(headers.get("X-User-Email")).toBe("alice@example.com");

    fetchSpy.mockRestore();
    vi.mocked(getSession).mockRestore();
  });

  it("fetch omits user headers when no session exists", async () => {
    const { getSession } = await import("next-auth/react");
    (getSession as ReturnType<typeof vi.fn>).mockResolvedValue(null);

    const { createClientApi } = await import("@/lib/client-api");
    const api = createClientApi({ baseUrl: "http://localhost:8000" });

    const mockResponse = new Response(JSON.stringify({ ok: true }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockResponse);

    await api.fetch("/api/v1/projects");

    const [, init] = fetchSpy.mock.calls[0];
    const headers = new Headers(init?.headers);
    expect(headers.get("X-User-Id")).toBeNull();
    expect(headers.get("X-User-Email")).toBeNull();

    fetchSpy.mockRestore();
    vi.mocked(getSession).mockRestore();
  });

  it("fetch throws ClientApiError on non-ok response", async () => {
    const { getSession } = await import("next-auth/react");
    (getSession as ReturnType<typeof vi.fn>).mockResolvedValue(null);

    const mod = await import("@/lib/client-api");
    const api = mod.createClientApi({ baseUrl: "http://localhost:8000" });

    const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation(() => {
      return Promise.resolve(new Response("not found", { status: 404 }));
    });

    let caughtError: any;
    try {
      await api.fetch("/api/v1/projects/nonexistent");
    } catch (err) {
      caughtError = err;
    }

    expect(caughtError).toBeDefined();
    expect(caughtError.message).toContain("404");
    expect(caughtError.status).toBe(404);
    expect(caughtError.body).toBe("not found");

    fetchSpy.mockRestore();
    vi.mocked(getSession).mockRestore();
  });

  it("ClientApiError is a proper Error subclass", async () => {
    const { ClientApiError } = await import("@/lib/client-api");
    const err = new ClientApiError(500, "server error");
    expect(err).toBeInstanceOf(Error);
    expect(err.name).toBe("ClientApiError");
    expect(err.status).toBe(500);
    expect(err.body).toBe("server error");
    expect(err.message).toContain("500");
    expect(err.message).toContain("server error");
  });

  it("uses NEXT_PUBLIC_API_BASE_URL as default base URL", async () => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://custom:9999");
    const { createClientApi } = await import("@/lib/client-api");
    const api = createClientApi();

    const mockResponse = new Response(JSON.stringify([]), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(mockResponse);

    await api.fetch("/test");
    expect(fetchSpy.mock.calls[0][0]).toBe("http://custom:9999/test");

    fetchSpy.mockRestore();
    vi.unstubAllEnvs();
  });
});
