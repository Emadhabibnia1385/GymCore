import { createFileRoute } from "@tanstack/react-router";
import { TrainingPage } from "@/features/training";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/training/$id")({
	validateSearch: (raw: Record<string, unknown>): { fresh?: boolean } => (raw.fresh === true ? { fresh: true } : {}),
	beforeLoad: ({ context }) => requireRole(context.queryClient, "student"),
	component: Page,
});

function Page() {
	return <TrainingPage id={Number(Route.useParams().id)} fresh={Route.useSearch().fresh ?? false} />;
}
