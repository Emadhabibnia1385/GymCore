import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { meQuery } from "@/features/auth";
import { AdminDashboard, StudentHome } from "@/features/dashboard";
import { IncomePage } from "@/features/platform";

export const Route = createFileRoute("/_app/")({ component: Home });

function Home() {
	const { data: me } = useSuspenseQuery(meQuery);
	if (me.only_platform && me.runs_platform) return <IncomePage />;
	return me.role === "admin" ? <AdminDashboard /> : <StudentHome />;
}
