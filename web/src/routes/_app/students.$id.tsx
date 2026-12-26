import { createFileRoute } from "@tanstack/react-router";
import { StudentProfilePage } from "@/features/students";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/students/$id")({
	// The page of a list that sent the coach here names the tab to open.
	validateSearch: (search: Record<string, unknown>): { tab?: string } => (typeof search.tab === "string" ? { tab: search.tab } : {}),
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: Page,
});

function Page() {
	const { id } = Route.useParams();
	return <StudentProfilePage id={Number(id)} tab={Route.useSearch().tab} />;
}
