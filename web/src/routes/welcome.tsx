import { useQueryClient } from "@tanstack/react-query";
import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { meQuery, type Me } from "@/features/auth";
import { LoginPoster, NyxonCredit } from "@/features/brand";
import { WelcomeForm } from "@/features/platform";

export const Route = createFileRoute("/welcome")({ component: Welcome });

function Welcome() {
	const queryClient = useQueryClient();
	const navigate = useNavigate();
	// The invite rides after `#`, which a browser never sends to a server, so it is in no access log.
	const [token] = useState(() => window.location.hash.slice(1));
	async function signedIn(me: Me) {
		// Whoever was signed in before is forgotten; the invite stays, or it would be asked again and shown as used.
		queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== "welcome" });
		queryClient.setQueryData(meQuery.queryKey, me);
		await navigate({ to: "/", replace: true });
	}
	return (
		<main className="grid min-h-dvh grid-rows-[auto_1fr] lg:grid-cols-2 lg:grid-rows-1">
			<LoginPoster />
			<div className="flex flex-col items-center justify-center gap-8 px-page py-8">
				<div className="w-full max-w-sm"><WelcomeForm token={token} onDone={(me) => void signedIn(me)} /></div>
				<NyxonCredit />
			</div>
		</main>
	);
}
