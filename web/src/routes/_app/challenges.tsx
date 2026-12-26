import { createFileRoute } from "@tanstack/react-router";
import { ChallengesPage } from "@/features/habits";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/challenges")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: ChallengesPage,
});
