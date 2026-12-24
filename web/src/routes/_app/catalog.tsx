import { createFileRoute } from "@tanstack/react-router";
import { CatalogPage } from "@/features/catalog";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/catalog")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: CatalogPage,
});
