import { createFileRoute } from "@tanstack/react-router";
import { BoardPage } from "@/features/progress";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/monitor")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: BoardPage,
});
