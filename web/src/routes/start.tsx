import { createFileRoute } from "@tanstack/react-router";
import { LoginPoster, NyxonCredit } from "@/features/brand";
import { StartForm } from "@/features/platform";

export const Route = createFileRoute("/start")({ component: Start });

function Start() {
	return (
		<main className="grid min-h-dvh grid-rows-[auto_1fr] lg:grid-cols-2 lg:grid-rows-1">
			<LoginPoster />
			<div className="flex flex-col items-center justify-center gap-8 px-page py-8">
				<div className="w-full max-w-sm"><StartForm /></div>
				<NyxonCredit />
			</div>
		</main>
	);
}
