import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";

export type MyWaiting = { chat: boolean; unread: number; habits: boolean; classes: boolean; health: boolean; contracts: { id: number; title: string }[] };
export type CoachWaiting = { unread: number; forms: number; health: number };

// Asked again every minute: the menu's counts are how a message is noticed while the panel is open.
export const myWaitingQuery = queryOptions({ queryKey: ["me", "waiting"], queryFn: () => apiFetch<MyWaiting>("/api/me/waiting"), refetchInterval: 60_000 });
export const coachWaitingQuery = queryOptions({ queryKey: ["admin", "waiting"], queryFn: () => apiFetch<CoachWaiting>("/api/admin/waiting"), refetchInterval: 60_000 });
