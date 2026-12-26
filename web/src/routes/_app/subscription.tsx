import { createFileRoute } from "@tanstack/react-router";
import { SubscriptionPage } from "@/features/platform";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/subscription")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: SubscriptionPage,
});
