import { createFileRoute } from "@tanstack/react-router";
import { PricingPage } from "@/features/insights";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/finance/pricing")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: PricingPage,
});
