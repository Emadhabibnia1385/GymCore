import { queryOptions } from "@tanstack/react-query";
import { ApiError, apiFetch } from "@/shared/api";
import { t } from "@/strings";

/** Whose assistant: the coach's own, or the one students talk to. */
export type Side = "coach" | "student";
const BASE: Record<Side, string> = { coach: "/api/admin/assistant", student: "/api/me/assistant" };

export type ChatRow = { id: number; title: string; at: string };
export type Offer = { id: number; title: string; price: number };
export type Rating = "good" | "wrong" | "incomplete" | "misunderstood" | "not_done";
export type Message = { id: number; at: string; role: "user" | "assistant"; text: string; photos: number; tools: { title: string; ok: boolean }[]; offer: Offer | null; rating: Rating | null };
export type Card = { title: string; details: [string, string][] };
export type Chat = ChatRow & { messages: Message[]; pending: Card[] };

export type Figures = { kcal: number; protein: number; carbs: number; fat: number };
export type Meal = Figures & { id: number; title: string; date: string };
export type Day = { meals: Meal[]; total: Figures; target: Figures | null };
export type CoachState = { ready: boolean; hears: boolean; name: string; chats: ChatRow[] };
export type StudentState = { open: boolean; hears: boolean; name: string; left: number; chats: ChatRow[]; day: Day };

export const coachStateQuery = queryOptions({ queryKey: ["assistant", "coach"], queryFn: () => apiFetch<CoachState>(BASE.coach) });
export const studentStateQuery = queryOptions({ queryKey: ["assistant", "student"], queryFn: () => apiFetch<StudentState>(BASE.student) });
export const chatQuery = (side: Side, id: number) => queryOptions({ queryKey: ["assistant", side, "chat", id], queryFn: () => apiFetch<Chat>(`${BASE[side]}/chats/${id}`) });
export const removeChat = (side: Side, id: number) => apiFetch(`${BASE[side]}/chats/${id}`, { method: "DELETE" });
export const rateMessage = (side: Side, id: number, rating: Rating, text = "") => apiFetch(`${BASE[side]}/messages/${id}/rate`, { method: "POST", body: JSON.stringify({ rating, text }) });
export const removeMeal = (id: number) => apiFetch<Day>(`${BASE.student}/meals/${id}`, { method: "DELETE" });

// --- an answer, as it comes ---

export type Said =
	| { type: "chat"; id: number }
	| { type: "text"; text: string }
	| { type: "tool"; title: string }
	| { type: "error"; message: string }
	| { type: "ping" | "done" };

/** One JSON object per line; a line may arrive in pieces. */
export async function* readLines(body: ReadableStream<Uint8Array>): AsyncGenerator<Said> {
	const reader = body.getReader();
	const decoder = new TextDecoder();
	let rest = "";
	for (;;) {
		const { done, value } = await reader.read();
		rest += decoder.decode(value, { stream: !done });
		const lines = rest.split("\n");
		rest = lines.pop() ?? "";
		for (const line of lines) if (line) yield JSON.parse(line) as Said;
		if (done) return;
	}
}

async function post(path: string, init: RequestInit): Promise<Response> {
	const response = await fetch(path, { method: "POST", credentials: "same-origin", ...init });
	if (!response.ok || !response.body) {
		const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
		throw new ApiError(response.status, typeof body?.detail === "string" ? body.detail : t.errors.generic);
	}
	return response;
}

async function* listen(path: string, init: RequestInit): AsyncGenerator<Said> {
	const { body } = await post(path, init);
	if (body) yield* readLines(body);
}

/** What is said in a recording. */
export async function hear(side: Side, sound: Blob): Promise<{ text: string }> {
	const form = new FormData();
	form.set("sound", sound, "voice");
	return (await post(`${BASE[side]}/voice`, { body: form })).json();
}

export function ask(side: Side, chat: number | null, text: string, photos: Blob[]): AsyncGenerator<Said> {
	const form = new FormData();
	form.set("text", text);
	if (chat !== null) form.set("chat_id", String(chat));
	for (const photo of photos) form.append("photos", photo, "photo.jpg");
	return listen(`${BASE[side]}/ask`, { body: form });
}

export const decide = (side: Side, chat: number, approve: boolean) =>
	listen(`${BASE[side]}/chats/${chat}/decide`, { body: JSON.stringify({ approve }), headers: { "Content-Type": "application/json" } });

// --- the coach's settings for it ---

export type Provider = "anthropic" | "openai";
export type Usage = { questions: number; tokens_in: number; tokens_cached: number; tokens_out: number };
type Choices = { provider: Provider; model: string; student_model: string; base_url: string; name: string; rules: string; students: boolean; daily: number; monthly: number };
export type Config = Choices & { ready: boolean; has_key: boolean; key_hint: string; has_voice_key: boolean; voice_key_hint: string; default_model: string; default_student_model: string; coach_usage: Usage; student_usage: Usage };
/** `key`: absent leaves it, empty removes it. */
export type ConfigChange = Choices & { key?: string; voice_key?: string };
export type Note = { id: number; text: string; date: string };

export const configQuery = queryOptions({ queryKey: ["assistant", "config"], queryFn: () => apiFetch<Config>(`${BASE.coach}/config`) });
export const saveConfig = (body: ConfigChange) => apiFetch<Config>(`${BASE.coach}/config`, { method: "PUT", body: JSON.stringify(body) });
export const testConfig = () => apiFetch<{ message: string }>(`${BASE.coach}/config/test`, { method: "POST" });
export const notesQuery = queryOptions({ queryKey: ["assistant", "notes"], queryFn: () => apiFetch<Note[]>(`${BASE.coach}/notes`) });
export const addNote = (text: string) => apiFetch<Note[]>(`${BASE.coach}/notes`, { method: "POST", body: JSON.stringify({ text }) });
export const removeNote = (id: number) => apiFetch<Note[]>(`${BASE.coach}/notes/${id}`, { method: "DELETE" });
