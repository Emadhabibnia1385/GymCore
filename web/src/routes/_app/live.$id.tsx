import { createFileRoute } from "@tanstack/react-router";
import { LivePage } from "@/features/training";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/live/$id")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "student"),
	component: Page,
});

function Page() {
	return <LivePage workout={Number(Route.useParams().id)} />;
}
