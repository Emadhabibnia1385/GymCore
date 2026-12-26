import { createFileRoute } from "@tanstack/react-router";
import { ConnectionsPage } from "@/features/connections";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/connections")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: ConnectionsPage,
});
