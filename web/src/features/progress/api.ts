import { queryOptions } from "@tanstack/react-query";
import { bodyQuery, type Measurement, myBodyQuery, type Size, type Sizes } from "@/features/body/api";
import { apiFetch } from "@/shared/api";
import { uploadFile } from "@/shared/upload";

export const SCORES = ["training", "nutrition", "sleep", "energy", "calm"] as const;
export type Score = (typeof SCORES)[number];
export type Scores = Record<Score, number | null>;
export const WORDS = ["win", "obstacle", "pain", "question"] as const;
export type Words = Record<(typeof WORDS)[number], string | null>;

export type GoalStatus = "WAITING" | "ON_TRACK" | "BEHIND" | "AWAY" | "REACHED";
export type Goal = {
	id: number;
	metric: Size;
	label: string;
	start: number;
	target: number;
	latest: number;
	start_date: string;
	start_iso: string;
	due_date: string;
	due_iso: string;
	percent: number;
	expected: number;
	status: GoalStatus;
	forecast: string | null;
	path: { iso: string; value: number }[];
};
export type GoalDraft = { metric: Size; target: number; due_on: string; start: number | null; start_on: string | null };
export type CheckIn = Scores & Words & { id: number; date: string; iso: string; measurement_id: number | null; reply: string | null; is_reviewed: boolean };
export type Signal = { tone: "success" | "info" | "warning" | "danger"; text: string };
export type Lift = { exercise: string; change: number; points: { date: string; value: number }[] };
export type Analysis = { id: number; date: string; coach_text: string | null; student_text: string; is_shared: boolean };
export type ProgressPage = {
	request: string | null;
	goals: Goal[];
	check_ins: CheckIn[];
	signals: Signal[];
	lifts: Lift[];
	months: { label: string; days: number }[];
	body_fat: number | null;
	last_date: string | null;
	due_date: string | null;
	is_due: boolean;
	analyses: Analysis[];
	ai_ready: boolean;
};
export type BoardRow = { person_id: number; name: string; last_date: string | null; is_due: boolean; unread: number; percent: number | null; status: GoalStatus | null; weight: number | null; weight_change: number | null };

const send = <T>(method: string, path: string, body?: unknown) => apiFetch<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });

// Under the measurements' own keys, so a new measurement refreshes what is worked out from it.
export const progressQuery = (id: number) => queryOptions({ queryKey: [...bodyQuery(id).queryKey, "progress"], queryFn: () => apiFetch<ProgressPage>(`/api/admin/students/${id}/progress`) });
export const myProgressQuery = queryOptions({ queryKey: [...myBodyQuery.queryKey, "progress"], queryFn: () => apiFetch<ProgressPage>("/api/me/progress") });
export const boardQuery = queryOptions({ queryKey: ["admin", "progress"], queryFn: () => apiFetch<BoardRow[]>("/api/admin/progress") });

export const saveGoal = (person: number, id: number | null, goal: GoalDraft) => (id === null ? send("POST", `/api/admin/students/${person}/goals`, goal) : send("PUT", `/api/admin/goals/${id}`, goal));
export const deleteGoal = (id: number) => send("DELETE", `/api/admin/goals/${id}`);
export const reviewCheckIn = (id: number, reply: string | null) => send("POST", `/api/admin/check-ins/${id}/review`, { reply });
export const writeAnalysis = (person: number) => send<Analysis>("POST", `/api/admin/students/${person}/analyses`);
export const shareAnalysis = (id: number, student_text: string) => send("POST", `/api/admin/analyses/${id}/share`, { student_text });
export const deleteAnalysis = (id: number) => send("DELETE", `/api/admin/analyses/${id}`);
export const sendCheckIn = (body: Words & { sizes: Partial<Sizes>; scores: Scores }) => send<CheckIn>("POST", "/api/me/check-ins", body);
export const setMyPhoto = (measurement: number, slot: number, file: File) => uploadFile<Measurement>(`/api/me/measurements/${measurement}/photos/${slot}`, file);
