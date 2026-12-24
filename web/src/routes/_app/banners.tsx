import { createFileRoute } from "@tanstack/react-router";
import { BannersPage } from "@/features/banners";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/banners")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: BannersPage,
});
