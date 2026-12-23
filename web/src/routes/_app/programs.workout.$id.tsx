import { createFileRoute } from "@tanstack/react-router";
import { MyWorkoutPage } from "@/features/workouts";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/programs/workout/$id")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "student"),
	component: Page,
});

function Page() {
	const { id } = Route.useParams();
	return <MyWorkoutPage id={Number(id)} />;
}
