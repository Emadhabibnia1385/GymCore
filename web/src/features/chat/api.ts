import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";
import { uploadFile } from "@/shared/upload";

export type Side = "coach" | "student";
export type Verdict = "WAITING" | "GOOD" | "FIX";
export type ChatRow = { id: number; kind: "DIRECT" | "GROUP"; title: string; person_id: number | null; avatar: number; last: string | null; at: string | null; unread: number; closed: boolean; can_write: boolean };
export type ChatList = { on: boolean; rows: ChatRow[] };
export type Message = { id: number; mine: boolean; from_coach: boolean; author: string; text: string | null; file: "photo" | "video" | null; gone: boolean; exercise: string | null; verdict: Verdict | null; removed: boolean; at: string };
export type Thread = { chat: ChatRow; messages: Message[]; older: boolean };
export type FormRow = { chat_id: number; student: string; message: Message };
export type GroupBody = { title: string; member_ids: number[]; members_write: boolean; closed: boolean };
export type Group = GroupBody & { members: { id: number; name: string }[] };
type Done = { message: string };

const BASE: Record<Side, string> = { coach: "/api/admin/chats", student: "/api/me/chats" };
const send = <T>(method: string, path: string, body?: unknown) => apiFetch<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });

export const chatsQuery = (side: Side) => queryOptions({ queryKey: ["chats", side], queryFn: () => apiFetch<ChatList>(BASE[side]), refetchInterval: 10_000 });
export const threadQuery = (side: Side, id: number) => queryOptions({ queryKey: ["chat", side, id], queryFn: () => apiFetch<Thread>(`${BASE[side]}/${id}`), refetchInterval: 5_000 });
export const olderMessages = (side: Side, id: number, before: number) => apiFetch<Thread>(`${BASE[side]}/${id}?before=${before}`);
export const sayText = (side: Side, id: number, text: string) => send<Thread>("POST", `${BASE[side]}/${id}/messages`, { text });
export const sayFile = (side: Side, id: number, file: File, fields: { kind: "photo" | "video"; text?: string; exercise?: string }) => uploadFile<Thread>(`${BASE[side]}/${id}/files`, file, { kind: fields.kind, text: fields.text ?? "", exercise: fields.exercise ?? "" });
export const markRead = (side: Side, id: number, upTo: number) => send<Done>("POST", `${BASE[side]}/${id}/read`, { up_to: upTo });
export const takeBack = (side: Side, id: number, message: number) => send<Done>("DELETE", `${BASE[side]}/${id}/messages/${message}`);
export const fileOf = (side: Side, id: number, message: number) => `${BASE[side]}/${id}/messages/${message}/file`;
export const leaveGroup = (id: number) => send<Done>("POST", `${BASE.student}/${id}/leave`);

export const switchChat = (on: boolean) => send<Done>("PUT", `${BASE.coach}/switch`, { on });
export const openTalk = (person: number) => send<ChatRow>("POST", `${BASE.coach}/students/${person}`);
export const formsQuery = queryOptions({ queryKey: ["chats", "coach", "forms"], queryFn: () => apiFetch<FormRow[]>(`${BASE.coach}/forms`) });
export const judge = (message: number, verdict: "GOOD" | "FIX", text: string) => send<Done>("POST", `${BASE.coach}/forms/${message}`, { verdict, text: text.trim() || null });
export const groupQuery = (id: number) => queryOptions({ queryKey: ["chats", "coach", "group", id], queryFn: () => apiFetch<Group>(`${BASE.coach}/groups/${id}`) });
export const saveGroup = (id: number | null, body: GroupBody) => (id === null ? send<ChatRow>("POST", `${BASE.coach}/groups`, body).then((row) => row.id) : send<Group>("PUT", `${BASE.coach}/groups/${id}`, body).then(() => id));
export const deleteGroup = (id: number) => send<Done>("DELETE", `${BASE.coach}/groups/${id}`);
