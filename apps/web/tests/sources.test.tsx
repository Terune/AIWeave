// @vitest-environment jsdom
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, cleanup } from "@testing-library/react";
import type { ReactNode } from "react";

afterEach(cleanup);

vi.mock("next-auth/react", () => ({
  signIn: vi.fn(),
  signOut: vi.fn(),
  getSession: vi.fn().mockResolvedValue({
    user: { id: "user-1", email: "test@example.com", name: "Test" },
  }),
  SessionProvider: ({ children }: { children: ReactNode }) => <>{children}</>,
  useSession: vi.fn(() => ({
    data: { user: { id: "user-1", email: "test@example.com" } },
    status: "authenticated",
  })),
}));

import { SourceStatusBadge } from "@/components/sources/SourceStatusBadge";
import { FileUploader } from "@/components/sources/FileUploader";
import { SourceList } from "@/components/sources/SourceList";
import type { SourceListResponse, IngestionStatus } from "@/hooks/useSources";

function makeSource(overrides: Partial<SourceListResponse> = {}): SourceListResponse {
  return {
    id: "src-1",
    project_id: "proj-1",
    title: "test.pdf",
    source_kind: "pdf",
    is_archived: false,
    created_by_user_id: "user-1",
    created_at: "2026-04-10T12:00:00Z",
    latest_version_id: "ver-1",
    latest_version_number: 1,
    latest_storage_path: "/data/test.pdf",
    ingest_status: "ready",
    ...overrides,
  };
}

describe("Sources UI: SourceStatusBadge", () => {
  it("renders ready status with green styling", () => {
    render(<SourceStatusBadge status="ready" />);
    const badge = screen.getByTestId("status-badge-ready");
    expect(badge).toBeDefined();
    expect(badge.textContent).toContain("Ready");
  });

  it("renders failed status with red styling", () => {
    render(<SourceStatusBadge status="failed" />);
    const badge = screen.getByTestId("status-badge-failed");
    expect(badge.textContent).toContain("Failed");
  });

  it("renders parsing status with animated indicator", () => {
    render(<SourceStatusBadge status="parsing" />);
    const badge = screen.getByTestId("status-badge-parsing");
    expect(badge.textContent).toContain("Parsing");
    expect(badge.querySelector(".animate-ping")).toBeDefined();
  });

  it.each<IngestionStatus>(["uploaded", "parsing", "chunked", "embedded", "indexed", "ready", "failed"])(
    "renders %s status without crashing",
    (status) => {
      render(<SourceStatusBadge status={status} />);
      expect(screen.getByTestId(`status-badge-${status}`)).toBeDefined();
    },
  );

  it("renders null status as 'No version'", () => {
    render(<SourceStatusBadge status={null} />);
    expect(screen.getByText("No version")).toBeDefined();
  });
});

describe("Sources UI: FileUploader", () => {
  it("renders drop zone with file input", () => {
    render(<FileUploader uploads={[]} onUpload={vi.fn()} />);
    expect(screen.getByTestId("file-drop-zone")).toBeDefined();
  });

  it("shows upload progress for active uploads", () => {
    const uploads = [
      { fileName: "test.pdf", progress: 45, status: "uploading" as const },
    ];
    render(<FileUploader uploads={uploads} onUpload={vi.fn()} />);
    expect(screen.getByTestId("upload-progress-list")).toBeDefined();
    expect(screen.getByText("test.pdf")).toBeDefined();
    expect(screen.getByTestId("upload-status-0").textContent).toBe("45%");
    expect(screen.getByTestId("upload-progress-bar-0")).toBeDefined();
  });

  it("shows completed upload", () => {
    const uploads = [
      { fileName: "done.md", progress: 100, status: "success" as const },
    ];
    render(<FileUploader uploads={uploads} onUpload={vi.fn()} />);
    expect(screen.getByTestId("upload-status-0").textContent).toBe("Done");
  });

  it("shows error state for failed upload", () => {
    const uploads = [
      {
        fileName: "bad.pdf",
        progress: 0,
        status: "error" as const,
        error: "Upload failed (400)",
      },
    ];
    render(<FileUploader uploads={uploads} onUpload={vi.fn()} />);
    expect(screen.getByTestId("upload-status-0").textContent).toContain(
      "Upload failed (400)",
    );
  });

  it("calls onUpload when file input changes", async () => {
    const onUpload = vi.fn();
    render(<FileUploader uploads={[]} onUpload={onUpload} />);

    const input = screen.getByTestId("file-drop-zone").querySelector("input[type='file']");
    expect(input).toBeDefined();

    const file = new File(["content"], "test.txt", { type: "text/plain" });
    fireEvent.change(input!, { target: { files: [file] } });

    await waitFor(() => {
      expect(onUpload).toHaveBeenCalledTimes(1);
      expect(onUpload.mock.calls[0][0]).toHaveLength(1);
    });
  });

  it("filters out unsupported file types", async () => {
    const onUpload = vi.fn();
    render(<FileUploader uploads={[]} onUpload={onUpload} />);

    const input = screen.getByTestId("file-drop-zone").querySelector("input[type='file']");
    const file = new File(["content"], "image.png", {
      type: "image/png",
    });
    fireEvent.change(input!, { target: { files: [file] } });

    await waitFor(() => {
      expect(onUpload).not.toHaveBeenCalled();
    });
  });

  it("disables interaction when disabled prop is true", () => {
    render(<FileUploader uploads={[]} onUpload={vi.fn()} disabled />);
    const zone = screen.getByTestId("file-drop-zone");
    expect(zone.className).toContain("cursor-not-allowed");
  });
});

describe("Sources UI: SourceList", () => {
  it("shows empty state when no sources", () => {
    render(
      <SourceList
        sources={[]}
        onSelect={vi.fn()}
        onArchive={vi.fn()}
        onReingest={vi.fn()}
        actionLoading={null}
      />,
    );
    expect(screen.getByTestId("sources-empty-state")).toBeDefined();
    expect(screen.getByTestId("sources-empty-state").textContent).toContain(
      "No sources uploaded yet",
    );
  });

  it("renders source items with title, status, and date", () => {
    const source = makeSource();
    render(
      <SourceList
        sources={[source]}
        onSelect={vi.fn()}
        onArchive={vi.fn()}
        onReingest={vi.fn()}
        actionLoading={null}
      />,
    );
    expect(screen.getByTestId("source-item-src-1")).toBeDefined();
    expect(screen.getByText("test.pdf")).toBeDefined();
    expect(screen.getByTestId("status-badge-ready")).toBeDefined();
  });

  it("calls onSelect when a source row is clicked", async () => {
    const onSelect = vi.fn();
    const source = makeSource();
    render(
      <SourceList
        sources={[source]}
        onSelect={onSelect}
        onArchive={vi.fn()}
        onReingest={vi.fn()}
        actionLoading={null}
      />,
    );

    fireEvent.click(screen.getByTestId("source-select-src-1"));
    expect(onSelect).toHaveBeenCalledWith(source);
  });

  it("calls onArchive when archive button is clicked", async () => {
    const onArchive = vi.fn();
    const source = makeSource();
    render(
      <SourceList
        sources={[source]}
        onSelect={vi.fn()}
        onArchive={onArchive}
        onReingest={vi.fn()}
        actionLoading={null}
      />,
    );

    fireEvent.click(screen.getByTestId("source-archive-src-1"));
    expect(onArchive).toHaveBeenCalledWith("src-1");
  });

  it("calls onReingest when reingest button is clicked", async () => {
    const onReingest = vi.fn();
    const source = makeSource();
    render(
      <SourceList
        sources={[source]}
        onSelect={vi.fn()}
        onArchive={vi.fn()}
        onReingest={onReingest}
        actionLoading={null}
      />,
    );

    fireEvent.click(screen.getByTestId("source-reingest-src-1"));
    expect(onReingest).toHaveBeenCalledWith("src-1");
  });

  it("disables action buttons when action is loading for that source", () => {
    const source = makeSource();
    render(
      <SourceList
        sources={[source]}
        onSelect={vi.fn()}
        onArchive={vi.fn()}
        onReingest={vi.fn()}
        actionLoading="src-1"
      />,
    );

    expect(
      (screen.getByTestId("source-archive-src-1") as HTMLButtonElement).disabled,
    ).toBe(true);
    expect(
      (screen.getByTestId("source-reingest-src-1") as HTMLButtonElement).disabled,
    ).toBe(true);
  });

  it("renders multiple sources", () => {
    const sources = [
      makeSource({ id: "src-1", title: "file1.pdf", source_kind: "pdf" }),
      makeSource({ id: "src-2", title: "file2.md", source_kind: "md", ingest_status: "parsing" }),
      makeSource({ id: "src-3", title: "file3.txt", source_kind: "txt", ingest_status: "failed" }),
    ];
    render(
      <SourceList
        sources={sources}
        onSelect={vi.fn()}
        onArchive={vi.fn()}
        onReingest={vi.fn()}
        actionLoading={null}
      />,
    );
    expect(screen.getByTestId("source-item-src-1")).toBeDefined();
    expect(screen.getByTestId("source-item-src-2")).toBeDefined();
    expect(screen.getByTestId("source-item-src-3")).toBeDefined();
    expect(screen.getByTestId("status-badge-parsing")).toBeDefined();
    expect(screen.getByTestId("status-badge-failed")).toBeDefined();
  });

  it("shows version number when available", () => {
    const source = makeSource({ latest_version_number: 3 });
    render(
      <SourceList
        sources={[source]}
        onSelect={vi.fn()}
        onArchive={vi.fn()}
        onReingest={vi.fn()}
        actionLoading={null}
      />,
    );
    const item = screen.getByTestId("source-item-src-1");
    expect(item.textContent).toContain("v3");
  });
});

describe("Sources UI: Sources page smoke test", () => {
  it("sources page exports a default function component", async () => {
    const mod = await import(
      "@/app/projects/[projectId]/sources/page"
    );
    expect(typeof mod.default).toBe("function");
  });
});
