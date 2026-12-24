import { createFileRoute } from "@tanstack/react-router";
import { RulesPage } from "@/features/nutrition";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/nutrition-rules")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: RulesPage,
});
