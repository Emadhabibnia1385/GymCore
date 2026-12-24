import { createFileRoute } from "@tanstack/react-router";
import { StudentWorkoutsPage } from "@/features/workouts";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/plans/student/$id")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: Page,
});

function Page() {
	const { id } = Route.useParams();
	return <StudentWorkoutsPage key={id} id={Number(id)} />;
}
