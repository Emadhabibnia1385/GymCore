import { createFileRoute } from "@tanstack/react-router";
import { AnalysisPage } from "@/features/insights";
import { requireRole } from "@/shared/guards";

export const Route = createFileRoute("/_app/finance/analysis")({
	beforeLoad: ({ context }) => requireRole(context.queryClient, "admin"),
	component: AnalysisPage,
});
