import { createFileRoute } from "@tanstack/react-router";
import { PaymentsPage } from "@/features/payments";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/payments")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "student"),
	component: PaymentsPage,
});
