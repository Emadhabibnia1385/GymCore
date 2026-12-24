import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { OrderPage, type OrderTab } from "@/features/order";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/order")({
	validateSearch: (raw: Record<string, unknown>): { tab?: OrderTab } => (raw.tab === "online" || raw.tab === "class" ? { tab: raw.tab } : {}),
	beforeLoad: ({ context }) => requireRole(context.queryClient, "student"),
	component: Page,
});

function Page() {
	const navigate = useNavigate();
	return <OrderPage tab={Route.useSearch().tab} onTab={(tab) => void navigate({ to: "/order", search: { tab }, replace: true })} />;
}
