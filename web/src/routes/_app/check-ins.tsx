import { createFileRoute } from "@tanstack/react-router";
import { BoardPage } from "@/features/checkins";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/check-ins")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: BoardPage,
});
