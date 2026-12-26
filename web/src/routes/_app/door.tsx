import { createFileRoute } from "@tanstack/react-router";
import { ArrivePage } from "@/features/groupclasses";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/door")({
	// The router reads «code=01234567» as a number and would drop its first zero.
	validateSearch: (raw: Record<string, unknown>): { code?: string } => (/^\d{1,8}$/.test(String(raw.code ?? "")) ? { code: String(raw.code).padStart(8, "0") } : {}),
	beforeLoad: ({ context }) => requireRole(context.queryClient, "student"),
	component: Page,
});

function Page() {
	return <ArrivePage scanned={Route.useSearch().code} />;
}
