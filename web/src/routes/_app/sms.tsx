import { createFileRoute } from "@tanstack/react-router";
import { SmsPage } from "@/features/selling";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/sms")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: SmsPage,
});
