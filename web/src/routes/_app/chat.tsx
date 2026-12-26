import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useCallback } from "react";
import { meQuery } from "@/features/auth";
import { ChatPage } from "@/features/chat";

type Search = { c?: number; form?: string };

export const Route = createFileRoute("/_app/chat")({
	validateSearch: (raw: Record<string, unknown>): Search => ({
		...(Number.isInteger(Number(raw.c)) && Number(raw.c) > 0 ? { c: Number(raw.c) } : {}),
		...(typeof raw.form === "string" && raw.form ? { form: raw.form.slice(0, 150) } : {}),
	}),
	component: Page,
});

function Page() {
	const { data: me } = useSuspenseQuery(meQuery);
	const { c, form } = Route.useSearch();
	const navigate = useNavigate();
	const open = useCallback((id: number | null) => void navigate({ to: "/chat", search: id === null ? {} : { c: id, ...(form ? { form } : {}) }, replace: true }), [navigate, form]);
	return <ChatPage side={me.role === "admin" ? "coach" : "student"} chat={c ?? null} form={form} onOpen={open} />;
}
