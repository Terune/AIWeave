import { auth } from "@/auth/config";
import { redirect } from "next/navigation";
import { DraftList } from "@/components/drafts/DraftList";

export default async function DraftsPage({
  params,
}: {
  params: { projectId: string };
}) {
  const session = await auth();
  if (!session) redirect("/signin");

  return <DraftList projectId={params.projectId} />;
}
