import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { LoginPoster, NyxonCredit } from "@/features/brand";
import { StartForm } from "@/features/platform";

export const Route = createFileRoute("/start")({
	// `?ask=true`: only to be called back, no panel yet.
	validateSearch: (search: Record<string, unknown>): { ask?: boolean } => (search.ask === true || search.ask === "true" ? { ask: true } : {}),
	component: Start,
});

function Start() {
	const { ask = false } = Route.useSearch();
	const navigate = useNavigate();
	return (
		<main className="grid min-h-dvh grid-rows-[auto_1fr] lg:grid-cols-2 lg:grid-rows-1">
			<LoginPoster />
			<div className="flex flex-col items-center gap-8 px-page pt-8 pb-6">
				<div className="my-auto w-full max-w-sm"><StartForm ask={ask} onAsk={(next) => void navigate({ to: "/start", search: next ? { ask: true } : {}, replace: true })} /></div>
				<NyxonCredit />
			</div>
		</main>
	);
}
