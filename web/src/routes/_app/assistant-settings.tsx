import { createFileRoute } from "@tanstack/react-router";
import { AssistantSettingsPage } from "@/features/assistant";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/assistant-settings")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: AssistantSettingsPage,
});
