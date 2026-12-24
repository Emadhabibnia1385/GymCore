import { createFileRoute } from "@tanstack/react-router";
import { AppearancePage } from "@/features/brand";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/appearance")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: AppearancePage,
});
