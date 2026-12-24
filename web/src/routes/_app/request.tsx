import { createFileRoute, redirect } from "@tanstack/react-router";

/** Asking for a class is part of «سفارش دوره» now; slides and old links still point here. */
export const Route = createFileRoute("/_app/request")({
	beforeLoad: () => { throw redirect({ to: "/order", search: { tab: "class" }, replace: true }); },
});
