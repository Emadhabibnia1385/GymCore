import { createFileRoute } from "@tanstack/react-router";
import { CustomersPage } from "@/features/platform";
import { requirePlatform } from "@/shared/guards";

export const Route = createFileRoute("/_app/customers")({
	beforeLoad: ({ context }) => requirePlatform(context.queryClient),
	component: CustomersPage,
});
