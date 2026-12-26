import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { GROWTH_TABS, GrowthPage, type GrowthTab } from "@/features/growth";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/growth")({
	validateSearch: (raw: Record<string, unknown>): { tab?: GrowthTab } => (GROWTH_TABS.includes(raw.tab as GrowthTab) ? { tab: raw.tab as GrowthTab } : {}),
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: Page,
});

function Page() {
	const navigate = useNavigate();
	return <GrowthPage tab={Route.useSearch().tab ?? "advice"} onTab={(tab) => void navigate({ to: "/growth", search: { tab }, replace: true })} />;
}
