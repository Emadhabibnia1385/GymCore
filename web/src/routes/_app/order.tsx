import { createFileRoute } from "@tanstack/react-router";
import { OrderPage } from "@/features/order";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/order")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "student"),
	component: OrderPage,
});
