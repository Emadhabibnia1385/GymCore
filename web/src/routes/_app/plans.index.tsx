import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { PlansPage, type PlansSearch, type PlansTab } from "@/features/plans";
import { requireRole } from "@/shared/guards";

const TABS: readonly PlansTab[] = ["build", "templates", "nutrition", "send", "packages", "bank", "types"];

export const Route = createFileRoute("/_app/plans/")({
	validateSearch: (raw: Record<string, unknown>): PlansSearch => ({
		tab: TABS.find((tab) => tab === raw.tab),
		person: Number(raw.person) > 0 ? Number(raw.person) : undefined,
		name: typeof raw.name === "string" ? raw.name : undefined,
	}),
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: Page,
});

function Page() {
	const navigate = useNavigate();
	return <PlansPage search={Route.useSearch()} onSearch={(search) => void navigate({ to: "/plans", search, replace: true })} />;
}
