import { createFileRoute } from "@tanstack/react-router";
import { SystemPage } from "@/features/system";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/system")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: SystemPage,
});
