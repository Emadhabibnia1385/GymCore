import { createFileRoute } from "@tanstack/react-router";
import { CaloriesPage } from "@/features/calories";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/calories")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "student"),
	component: CaloriesPage,
});
