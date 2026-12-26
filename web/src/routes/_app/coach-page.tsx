import { createFileRoute } from "@tanstack/react-router";
import { CoachPageSetup } from "@/features/selling";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/coach-page")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: CoachPageSetup,
});
