import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { OrderPage, type OrderTab } from "@/features/order";
import { requireRole } from "@/shared/guards";
import { type OrderSearch, orderSearch } from "@/shared/orderSearch";

export const Route = createFileRoute("/_app/order")({
	validateSearch: (raw: Record<string, unknown>): { tab?: OrderTab } & OrderSearch => ({ ...orderSearch(raw), ...(raw.tab === "online" || raw.tab === "class" ? { tab: raw.tab } : {}) }),
	beforeLoad: ({ context }) => requireRole(context.queryClient, "student"),
	component: Page,
});

function Page() {
	const navigate = useNavigate();
	const { tab, product, code } = Route.useSearch();
	return <OrderPage tab={tab} product={product} code={code} onTab={(next) => void navigate({ to: "/order", search: { tab: next, product, code }, replace: true })} />;
}
