import { createFileRoute } from "@tanstack/react-router";
import { ContractPage } from "@/features/papers";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/contracts/$id")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "student"),
	component: Page,
});

function Page() {
	return <ContractPage id={Number(Route.useParams().id)} />;
}
