import { createFileRoute } from "@tanstack/react-router";
import { SubscriptionPage } from "@/features/platform";
import { requireRole } from "@/shared/guards";

const BACK = ["paid", "failed", "waiting"] as const;

export const Route = createFileRoute("/_app/subscription")({
	// Coming back from the bank: what the gateway answered.
	validateSearch: (search: Record<string, unknown>): { payment?: (typeof BACK)[number] } => {
		const payment = BACK.find((said) => said === search.payment);
		return payment ? { payment } : {};
	},
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: Page,
});

function Page() {
	return <SubscriptionPage payment={Route.useSearch().payment} />;
}
