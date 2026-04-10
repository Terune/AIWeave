export default function ProjectDetailPage({
  params,
}: {
  params: { projectId: string };
}) {
  return (
    <div data-testid="project-detail-content">
      <p className="text-gray-500">
        Project detail placeholder for {params.projectId}. Tab content will be added in later tasks.
      </p>
    </div>
  );
}
