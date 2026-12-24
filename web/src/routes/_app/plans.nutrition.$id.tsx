import { createFileRoute } from "@tanstack/react-router";
import { WeekPage } from "@/features/nutrition";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/plans/nutrition/$id")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: Page,
});

function Page() {
	const { id } = Route.useParams();
	return <WeekPage id={Number(id)} />;
}
