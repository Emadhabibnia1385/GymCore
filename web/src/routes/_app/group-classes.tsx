import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { meQuery } from "@/features/auth";
import { ClassesPage, MyClassesPage } from "@/features/groupclasses";

export const Route = createFileRoute("/_app/group-classes")({ component: Page });

function Page() {
	const { data: me } = useSuspenseQuery(meQuery);
	return me.role === "admin" ? <ClassesPage /> : <MyClassesPage />;
}
