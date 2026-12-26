import { createFileRoute } from "@tanstack/react-router";
import { ChannelsPage } from "@/features/platform";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/channels")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: ChannelsPage,
});
