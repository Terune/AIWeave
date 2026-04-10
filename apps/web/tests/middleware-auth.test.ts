import { describe, it, expect, vi, beforeEach } from "vitest";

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

describe("app-shell: middleware authorized callback", () => {
  let authConfig: any;

  beforeEach(async () => {
    vi.resetModules();
    const mod = await import("@/auth/config");
    authConfig = mod.authConfig;
  });

  function makeRequest(pathname: string) {
    return {
      nextUrl: new URL(pathname, "http://localhost:3000"),
    } as any;
  }

  const mockUser = { id: "user-1", email: "alice@example.com", name: "Alice" };

  it("allows API routes through without auth check", async () => {
    const result = await authConfig.callbacks.authorized({
      auth: null,
      request: makeRequest("/api/auth/callback/google"),
    });
    expect(result).toBe(true);
  });

  it("allows unauthenticated users to access sign-in page", async () => {
    const result = await authConfig.callbacks.authorized({
      auth: null,
      request: makeRequest("/signin"),
    });
    expect(result).toBe(true);
  });

  it("redirects authenticated users from sign-in to projects", async () => {
    const result = await authConfig.callbacks.authorized({
      auth: { user: mockUser },
      request: makeRequest("/signin"),
    });
    expect(result).toBeInstanceOf(Response);
    expect((result as Response).status).toBe(302);
    const location = (result as Response).headers.get("location");
    expect(location).toContain("/projects");
  });

  it("blocks unauthenticated users from protected pages", async () => {
    const result = await authConfig.callbacks.authorized({
      auth: null,
      request: makeRequest("/projects"),
    });
    expect(result).toBe(false);
  });

  it("allows authenticated users to access protected pages", async () => {
    const result = await authConfig.callbacks.authorized({
      auth: { user: mockUser },
      request: makeRequest("/projects"),
    });
    expect(result).toBe(true);
  });

  it("blocks unauthenticated users from project detail pages", async () => {
    const result = await authConfig.callbacks.authorized({
      auth: null,
      request: makeRequest("/projects/abc-123"),
    });
    expect(result).toBe(false);
  });

  it("blocks unauthenticated users from draft detail pages", async () => {
    const result = await authConfig.callbacks.authorized({
      auth: null,
      request: makeRequest("/projects/abc-123/drafts/draft-456"),
    });
    expect(result).toBe(false);
  });

  it("allows authenticated users to access draft detail pages", async () => {
    const result = await authConfig.callbacks.authorized({
      auth: { user: mockUser },
      request: makeRequest("/projects/abc-123/drafts/draft-456"),
    });
    expect(result).toBe(true);
  });
});

describe("app-shell: JWT and session callbacks", () => {
  let authConfig: any;

  beforeEach(async () => {
    vi.resetModules();
    const mod = await import("@/auth/config");
    authConfig = mod.authConfig;
  });

  it("JWT callback adds user id and email to token on sign-in", async () => {
    const token = { sub: "existing" };
    const user = { id: "user-42", email: "bob@example.com", name: "Bob" };
    const result = await authConfig.callbacks.jwt({ token, user });
    expect(result.id).toBe("user-42");
    expect(result.email).toBe("bob@example.com");
  });

  it("JWT callback preserves existing token when no new user", async () => {
    const token = { sub: "existing", id: "user-42" };
    const result = await authConfig.callbacks.jwt({ token, user: undefined });
    expect(result.id).toBe("user-42");
    expect(result.sub).toBe("existing");
  });

  it("session callback propagates token id to session user", async () => {
    const session = {
      user: { id: "", email: "bob@example.com", name: "Bob" },
    };
    const token = { id: "user-42" };
    const result = await authConfig.callbacks.session({ session, token });
    expect(result.user.id).toBe("user-42");
  });

  it("session callback preserves session without token", async () => {
    const session = {
      user: { id: "", email: "bob@example.com", name: "Bob" },
    };
    const result = await authConfig.callbacks.session({ session, token: null });
    expect(result.user.id).toBe("");
  });
});
