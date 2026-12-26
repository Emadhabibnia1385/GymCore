import { createFileRoute } from "@tanstack/react-router";
import { HealthPage } from "@/features/papers";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/health")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "student"),
	component: HealthPage,
});
