import { auth } from "@/auth/config";
import { redirect } from "next/navigation";
import DraftDetailClient from "@/components/drafts/DraftDetailClient";

export default function DraftDetailPage({
  params,
}: {
  params: { projectId: string; draftId: string };
}) {
  return <DraftDetailClient projectId={params.projectId} draftId={params.draftId} />;
}
