import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError } from "@/shared/api";
import { t } from "@/strings";
import { ask, chatQuery, decide, type Said, type Side } from "./api";

/** What is on its way: shown until the saved conversation holds it. */
export type Live = { at: Date; after: number; asked?: string; photos: string[]; answer: string; doing: string | null };
const LATE = 5 * 60_000; // an answer that has not come by then will not come

/** One conversation: what is saved, what is being said now, and the two ways to go on. */
export function useTalk(side: Side, first: number | null, onStart: (id: number) => void) {
	const queryClient = useQueryClient();
	const [id, setId] = useState(first);
	const [live, setLive] = useState<Live | null>(null);
	const [error, setError] = useState<string | null>(null);
	const saved = useQuery({
		...chatQuery(side, id ?? 0),
		enabled: id !== null,
		// The page was closed, or lost the line, before the answer: it is finished on the server.
		refetchInterval: ({ state }) => {
			const last = state.data?.messages.at(-1);
			return !live && !error && last?.role === "user" && Date.now() - Date.parse(last.at) < LATE ? 4000 : false;
		},
	});

	const after = saved.data?.messages.at(-1)?.id ?? 0; // what is saved later is already on screen as `live`

	/** Follows an answer to its end; false when it was refused before anything was saved. */
	async function follow(said: AsyncGenerator<Said>, start: Live): Promise<boolean> {
		setError(null);
		setLive(start);
		let isSaved = id !== null && start.asked === undefined;
		let isOver = false;
		let chat = id;
		try {
			for await (const one of said) {
				if (one.type === "chat") {
					isSaved = true;
					chat = one.id;
					setId(one.id);
					onStart(one.id);
				} else if (one.type === "text") setLive((now) => now && { ...now, answer: now.answer + one.text, doing: null });
				// The words before a tool are said again, better, after it.
				else if (one.type === "tool") setLive((now) => now && { ...now, answer: "", doing: one.title });
				else if (one.type === "error") { setError(one.message); isOver = true; }
				else if (one.type === "done") isOver = true;
			}
			if (!isOver) setError(t.assistant.cut);
		} catch (failure) {
			setError(failure instanceof ApiError ? failure.message : isSaved ? t.assistant.cut : t.errors.generic);
		}
		if (chat !== null) await queryClient.invalidateQueries({ queryKey: chatQuery(side, chat).queryKey });
		void queryClient.invalidateQueries({ queryKey: ["assistant", side], exact: true });
		setLive(null);
		return isSaved;
	}

	return {
		id,
		saved,
		live,
		error,
		setError,
		ask: (text: string, photos: Blob[], shown: string[]) => follow(ask(side, id, text, photos), { at: new Date(), after, asked: text, photos: shown, answer: "", doing: null }),
		decide: (approve: boolean) => follow(decide(side, id ?? 0, approve), { at: new Date(), after, photos: [], answer: "", doing: null }),
	};
}
