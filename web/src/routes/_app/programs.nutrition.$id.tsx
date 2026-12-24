import { createFileRoute } from "@tanstack/react-router";
import { MyNutritionPage } from "@/features/nutrition";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/programs/nutrition/$id")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "student"),
	component: Page,
});

function Page() {
	const { id } = Route.useParams();
	return <MyNutritionPage id={Number(id)} />;
}
