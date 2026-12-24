import { createFileRoute } from "@tanstack/react-router";
import { SiteRegistrationsPage } from "@/features/site";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/registrations")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: SiteRegistrationsPage,
});
