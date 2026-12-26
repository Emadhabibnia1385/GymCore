import { createFileRoute } from "@tanstack/react-router";
import { HabitsPage } from "@/features/habits";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/habits")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "student"),
	component: HabitsPage,
});
