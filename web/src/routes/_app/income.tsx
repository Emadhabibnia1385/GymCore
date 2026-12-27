import { createFileRoute } from "@tanstack/react-router";
import { IncomePage } from "@/features/platform";
import { requirePlatform } from "@/shared/guards";

export const Route = createFileRoute("/_app/income")({
	beforeLoad: ({ context }) => requirePlatform(context.queryClient),
	component: IncomePage,
});
