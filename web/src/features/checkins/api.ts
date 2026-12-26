import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";

export const SCORES = ["training", "food", "sleep", "energy", "stress"] as const;
export type ScoreKey = (typeof SCORES)[number];
export type CheckIn = Record<ScoreKey, number> & { id: number; week: string; weight: number | null; note: string | null; reply: string | null };
export type CheckInRow = CheckIn & { person_id: number; student: string; weight_change: number | null; low: boolean };
export type Board = { on: boolean; week: string; waiting: CheckInRow[]; answered: CheckInRow[]; missing: { person_id: number; student: string; phone: string | null }[] };
export type Mine = { on: boolean; week: string; /** The monthly report was sent this week, so this one is not asked for. */ reported: boolean; current: CheckIn | null; history: CheckIn[] };
export type Body = Record<ScoreKey, number> & { weight: number | null; note: string | null };

export const boardQuery = queryOptions({ queryKey: ["admin", "check-ins"], queryFn: () => apiFetch<Board>("/api/admin/weekly-check-ins") });
export const studentCheckInsQuery = (id: number) => queryOptions({ queryKey: ["admin", "check-ins", id], queryFn: () => apiFetch<CheckInRow[]>(`/api/admin/students/${id}/weekly-check-ins`) });
export const mineQuery = queryOptions({ queryKey: ["me", "check-ins"], queryFn: () => apiFetch<Mine>("/api/me/weekly-check-ins") });
export const sendCheckIn = (body: Body) => apiFetch<Mine>("/api/me/weekly-check-ins", { method: "POST", body: JSON.stringify(body) });
export const replyTo = (id: number, text: string) => apiFetch<Board>(`/api/admin/weekly-check-ins/${id}/reply`, { method: "POST", body: JSON.stringify({ text }) });
