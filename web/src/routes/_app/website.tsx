import { createFileRoute } from "@tanstack/react-router";
import { WebsitePage } from "@/features/site";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/website")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: WebsitePage,
});
