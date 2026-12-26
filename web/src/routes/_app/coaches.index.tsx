import { createFileRoute } from "@tanstack/react-router";
import { PlatformPage } from "@/features/platform";
import { requirePlatform } from "@/shared/guards";

export const Route = createFileRoute("/_app/coaches/")({
	beforeLoad: ({ context }) => requirePlatform(context.queryClient),
	component: PlatformPage,
});
