import { createFileRoute } from "@tanstack/react-router";
import { BuilderPage } from "@/features/workouts";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/plans/workout/$id")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: Page,
});

function Page() {
	const { id } = Route.useParams();
	return <BuilderPage id={Number(id)} />;
}
