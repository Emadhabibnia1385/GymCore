import { createFileRoute } from "@tanstack/react-router";
import { DoorScreen } from "@/features/groupclasses";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/door-screen")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: DoorScreen,
});
