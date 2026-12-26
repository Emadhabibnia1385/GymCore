import { createFileRoute } from "@tanstack/react-router";
import { GatewayPage } from "@/features/selling";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/gateway")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: GatewayPage,
});
