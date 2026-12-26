import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";
import { uploadFile } from "@/shared/upload";

export type ReceiptStatus = "WAITING" | "APPROVED" | "REJECTED";
export type Debt = { course_id: number; title: string; start: string; total: number; paid: number; left: number };
export type Next = { course_id: number; title: string; amount: number | null; ends: string | null };
export type Receipt = { id: number; course_id: number | null; for_next: boolean; title: string; amount: number; date: string; status: ReceiptStatus; status_label: string; reject_reason: string | null };
export type MyPayments = { card: string | null; online: boolean; debts: Debt[]; next: Next[]; receipts: Receipt[]; paid: { id: number; title: string; amount: number; date: string }[] };

export type Deposit = { kind: "course" | "order"; id: number; person_id: number | null; name: string; title: string; amount: number; date: string; for_next: boolean; expected: number | null };
export type Ending = {
	course_id: number; person_id: number; student: string; class_title: string; days_left: number | null; remaining: number | null;
	tuition: number; gym_fee: number; next_tuition: number | null; next_gym_fee: number | null;
};
export type Saved = { ok: boolean; message: string };

export const myPaymentsQuery = queryOptions({ queryKey: ["me", "payments"], queryFn: () => apiFetch<MyPayments>("/api/me/payments") });
export const sendReceipt = (body: { course: number; amount: number; next: boolean; file: File }) =>
	uploadFile<MyPayments>("/api/me/payments/receipts", body.file, { course_id: String(body.course), amount: String(body.amount), for_next: String(body.next) });

export const depositsQuery = queryOptions({ queryKey: ["admin", "deposits"], queryFn: () => apiFetch<Deposit[]>("/api/admin/deposits") });
export const endingQuery = queryOptions({ queryKey: ["admin", "ending"], queryFn: () => apiFetch<Ending[]>("/api/admin/payments/ending") });
export type Reviewed = Receipt & { person_id: number; name: string; reviewed: string | null };
export const reviewedQuery = queryOptions({ queryKey: ["admin", "deposits", "reviewed"], queryFn: () => apiFetch<Reviewed[]>("/api/admin/deposits/reviewed") });
export const depositUrl = (id: number) => `/api/admin/deposits/${id}/receipt`;

const send = (method: string, path: string, body?: unknown) => apiFetch<Saved>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });
export const approveDeposit = (id: number, amount: number) => send("POST", `/api/admin/deposits/${id}/approve`, { amount });
export const rejectDeposit = (id: number, reason: string) => send("POST", `/api/admin/deposits/${id}/reject`, { reason });
export const setNextPrice = (course: number, body: { tuition: number; gym_fee: number; tell: boolean }) => send("PUT", `/api/admin/courses/${course}/next-price`, body);
export const remindDebt = (course: number) => send("POST", `/api/admin/courses/${course}/remind-debt`);
