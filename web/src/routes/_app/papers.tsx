import { createFileRoute } from "@tanstack/react-router";
import { PapersPage } from "@/features/papers";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/papers")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: PapersPage,
});
