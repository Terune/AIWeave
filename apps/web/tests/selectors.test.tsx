// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import type { ReactNode } from "react";

vi.mock("next-auth", () => ({
  default: vi.fn((config) => ({
    handlers: { GET: vi.fn(), POST: vi.fn() },
    auth: vi.fn(),
    signIn: vi.fn(),
    signOut: vi.fn(),
  })),
}));

vi.mock("next-auth/react", () => ({
  signIn: vi.fn(),
  signOut: vi.fn(),
  SessionProvider: ({ children }: { children: ReactNode }) => <>{children}</>,
  useSession: vi.fn(() => ({ data: null, status: "unauthenticated" })),
}));

describe("app-shell: sign-in button selectors", () => {
  beforeEach(() => {
    vi.resetModules();
  });

  it("sign-in button has correct data-testid for Google provider", async () => {
    const { SignInButton } = await import("@/components/sign-in-button");
    render(<SignInButton provider="google" label="Sign in with Google" />);
    const btn = screen.getByTestId("sign-in-google");
    expect(btn).toBeDefined();
    expect(btn.textContent).toBe("Sign in with Google");
  });

  it("sign-in button has correct data-testid for Microsoft provider", async () => {
    const { SignInButton } = await import("@/components/sign-in-button");
    render(<SignInButton provider="microsoft-entra-id" label="Sign in with Microsoft" />);
    const btn = screen.getByTestId("sign-in-microsoft-entra-id");
    expect(btn).toBeDefined();
    expect(btn.textContent).toBe("Sign in with Microsoft");
  });
});

describe("app-shell: sign-out button selector", () => {
  it("sign-out button has data-testid=sign-out-button", async () => {
    const { SignOutButton } = await import("@/components/sign-out-button");
    render(<SignOutButton />);
    const btn = screen.getByTestId("sign-out-button");
    expect(btn).toBeDefined();
    expect(btn.textContent).toBe("Sign out");
  });
});

describe("app-shell: auth provider wrapper", () => {
  it("AuthProvider renders children", async () => {
    const { AuthProvider } = await import("@/components/auth-provider");
    render(
      <AuthProvider>
        <div data-testid="child-content">Hello</div>
      </AuthProvider>,
    );
    expect(screen.getByTestId("child-content")).toBeDefined();
    expect(screen.getByTestId("child-content").textContent).toBe("Hello");
  });
});

describe("app-shell: route page content", () => {
  it("project detail page renders project id from params", async () => {
    const { default: ProjectDetailPage } = await import(
      "@/app/projects/[projectId]/page"
    );
    render(<ProjectDetailPage params={{ projectId: "proj-123" }} />);
    const el = screen.getByTestId("project-detail-content");
    expect(el).toBeDefined();
    expect(el.textContent).toContain("proj-123");
  });

  it("draft detail page renders draft id and back link", async () => {
    const { default: DraftDetailPage } = await import(
      "@/app/projects/[projectId]/drafts/[draftId]/page"
    );
    render(
      <DraftDetailPage params={{ projectId: "proj-123", draftId: "draft-456" }} />,
    );
    expect(screen.getByTestId("draft-detail-content")).toBeDefined();
    expect(screen.getByTestId("draft-title")).toBeDefined();
    expect(screen.getByTestId("draft-title").textContent).toContain("draft-456");
    expect(screen.getByTestId("back-to-project")).toBeDefined();
  });

  it("projects page has heading and create button selectors", async () => {
    vi.doMock("@/auth/config", () => ({
      auth: vi.fn().mockResolvedValue({
        user: { id: "user-1", email: "alice@example.com", name: "Alice" },
      }),
    }));
    vi.doMock("next/navigation", () => ({
      redirect: vi.fn(),
    }));

    const { default: ProjectsPage } = await import("@/app/projects/page");
    render(await ProjectsPage());
    expect(screen.getByTestId("projects-heading")).toBeDefined();
    expect(screen.getByTestId("projects-heading").textContent).toBe("Projects");
    expect(screen.getByTestId("create-project-button")).toBeDefined();
    expect(screen.getByTestId("project-list")).toBeDefined();
  });
});

describe("app-shell: project layout tab selectors", () => {
  it("project layout renders all tab links with correct testids", async () => {
    vi.doMock("@/auth/config", () => ({
      auth: vi.fn().mockResolvedValue({
        user: { id: "user-1", email: "alice@example.com", name: "Alice" },
      }),
    }));
    vi.doMock("next/navigation", () => ({
      redirect: vi.fn(),
    }));

    const { default: ProjectLayout } = await import(
      "@/app/projects/[projectId]/layout"
    );
    render(
      await ProjectLayout({
        children: <div data-testid="tab-content">Content</div>,
        params: { projectId: "proj-789" },
      }),
    );

    expect(screen.getByTestId("back-to-projects")).toBeDefined();
    expect(screen.getByTestId("project-title")).toBeDefined();
    expect(screen.getByTestId("project-title").textContent).toContain("proj-789");
    expect(screen.getByTestId("project-tabs")).toBeDefined();

    expect(screen.getByTestId("tab-sources")).toBeDefined();
    expect(screen.getByTestId("tab-ask-ai")).toBeDefined();
    expect(screen.getByTestId("tab-drafts")).toBeDefined();
    expect(screen.getByTestId("tab-document")).toBeDefined();

    expect(screen.getByTestId("tab-content")).toBeDefined();
  });
});
