import { createFileRoute } from "@tanstack/react-router";
import { CoachPage } from "@/features/platform";
import { requirePlatform } from "@/shared/guards";

export const Route = createFileRoute("/_app/coaches/$id")({
	beforeLoad: ({ context }) => requirePlatform(context.queryClient),
	component: Page,
});

function Page() {
	return <CoachPage id={Number(Route.useParams().id)} />;
}
