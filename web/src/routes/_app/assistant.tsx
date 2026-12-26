import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { CoachAssistantPage, StudentAssistantPage } from "@/features/assistant";
import { meQuery } from "@/features/auth";

export const Route = createFileRoute("/_app/assistant")({ component: Page });

function Page() {
	const { data: me } = useSuspenseQuery(meQuery);
	return me.role === "admin" ? <CoachAssistantPage /> : <StudentAssistantPage />;
}
