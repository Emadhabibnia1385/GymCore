import { createFileRoute } from "@tanstack/react-router";
import { CheckInPage } from "@/features/checkins";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/check-in")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "student"),
	component: CheckInPage,
});
