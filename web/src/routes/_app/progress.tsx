import { createFileRoute } from "@tanstack/react-router";
import { ProgressPage } from "@/features/body";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/progress")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "student"),
	component: ProgressPage,
});
