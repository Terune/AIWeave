import { auth } from "@/auth/config";
import { redirect } from "next/navigation";
import type { ReactNode } from "react";

export default async function ProjectLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: { projectId: string };
}) {
  const session = await auth();
  if (!session) redirect("/signin");

  return (
    <div className="mx-auto max-w-7xl px-4 py-6">
      <div className="mb-6">
        <a
          href="/projects"
          data-testid="back-to-projects"
          className="text-sm text-gray-500 hover:text-gray-700"
        >
          &larr; Back to Projects
        </a>
        <h1 data-testid="project-title" className="mt-2 text-xl font-bold">
          Project {params.projectId}
        </h1>
      </div>
      <nav data-testid="project-tabs" className="flex gap-1 border-b border-gray-200">
        <TabLink href={`/projects/${params.projectId}`} testId="tab-sources" label="Sources" />
        <TabLink href={`/projects/${params.projectId}/ask-ai`} testId="tab-ask-ai" label="Ask AI" />
        <TabLink href={`/projects/${params.projectId}?tab=drafts`} testId="tab-drafts" label="Drafts" />
        <TabLink href={`/projects/${params.projectId}?tab=document`} testId="tab-document" label="Main Document" />
      </nav>
      <div className="mt-6">{children}</div>
    </div>
  );
}

function TabLink({ href, testId, label }: { href: string; testId: string; label: string }) {
  return (
    <a
      href={href}
      data-testid={testId}
      className="px-4 py-2 text-sm font-medium text-gray-600 hover:border-b-2 hover:border-blue-500 hover:text-blue-600"
    >
      {label}
    </a>
  );
}
