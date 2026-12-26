import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";

export type Rate = { renewed: number; lost: number; rate: number | null };
export type Base = { months: number; income: number; expenses: number; net: number; payers: number; per_student: number | null; break_even: number | null };
export type Month = { label: string; billed: number; received: number; expenses: number; renewed: number; lost: number; pending: number };
export type Action = { key: string; tone: "danger" | "warning" | "info"; title: string; body: string };
export type Insights = {
	renewal: Rate;
	renewal_days: number;
	base: Base | null;
	student_value: number | null;
	top_share: number | null;
	forecast: { courses: number; full: number; expected: number | null; owed: number };
	months: Month[];
	debts: { key: string; label: string; count: number; amount: number }[];
	classes: (Rate & { title: string })[];
	actions: Action[];
};

export type Advice = {
	class_type_id: number;
	title: string;
	term: boolean;
	size: number;
	price: number;
	active: number;
	verdict: "RAISE" | "HOLD" | "FEW_DATA";
	verdict_label: string;
	suggested: number | null;
	percent: number;
	renewal: Rate;
	why: string[];
	cheap: { course_id: number; student: string; price: number; tuition: number; gym_fee: number }[];
};
export type Pricing = {
	base: Base | null;
	goal: number;
	inflation: number;
	plan: { amount: number; gap: number; price_percent: number | null; students: number | null } | null;
	classes: Advice[];
};

export type Option = { value: string; label: string };
export type ExitRequest = {
	id: number; course_id: number; person_id: number; student: string; class_title: string; reason_label: string;
	note: string | null; date: string; paid: number; used: number; refund: number; owed: number;
};
export type Exits = {
	days: number;
	total: number;
	stayed: number;
	requests: ExitRequest[];
	reasons: { key: string; label: string; count: number }[];
	said: { id: number; student: string; class_title: string; reason_label: string; note: string; date: string }[];
	options: Option[];
};
export type Question = { kind: "CANCEL" | "NOT_RENEWED" | null; course_id: number | null; title: string | null; reasons: Option[] };
export type ExitBody = { course_id: number; reason: string; note: string | null };
export type Saved = { ok: boolean; message: string };

export const insightsQuery = queryOptions({ queryKey: ["admin", "finance", "insights"], queryFn: () => apiFetch<Insights>("/api/admin/finance/insights") });
export const pricingQuery = queryOptions({ queryKey: ["admin", "finance", "pricing"], queryFn: () => apiFetch<Pricing>("/api/admin/finance/pricing") });
export const exitsQuery = queryOptions({ queryKey: ["admin", "exits"], queryFn: () => apiFetch<Exits>("/api/admin/exits") });
export const questionQuery = (courseId: number | null) =>
	queryOptions({ queryKey: ["me", "exits", courseId], queryFn: () => apiFetch<Question>(`/api/me/exits/question${courseId ? `?course_id=${courseId}` : ""}`) });

const send = <T>(method: string, path: string, body?: unknown) => apiFetch<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });
export const savePricing = (body: { goal: number; inflation: number }) => send<Saved>("PUT", "/api/admin/finance/pricing/settings", body);
export const applyPrice = (body: { class_type_id: number; price: number }) => send<Saved>("POST", "/api/admin/finance/pricing/apply", body);
export const markStayed = (id: number) => send<Saved>("POST", `/api/admin/exits/${id}/stayed`);
export const recordExit = (body: ExitBody) => send<Saved>("POST", "/api/admin/exits", body);
export const answerExit = (body: ExitBody) => send<Saved>("POST", "/api/me/exits", body);
