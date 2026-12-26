import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";
import { uploadFile } from "@/shared/upload";

export type OrderStatus = "FREE" | "PENDING" | "RECEIPT_SENT" | "APPROVED" | "REJECTED" | "CANCELLED";
export type Registration = {
	id: number; name: string; phone: string | null; form: string | null; date: string; person_id: number | null; confirmed: boolean;
	imported: boolean; product: string | null; amount: number | null; order_status: OrderStatus | null; order_label: string | null;
};
export type RegistrationDetail = Registration & {
	person_name: string | null; email: string | null; answers: { label: string; value: string | string[] }[]; files: { label: string; url: string }[];
	coupon: string | null; payment_method: string | null; has_receipt: boolean; reject_reason: string | null; package_id: number | null; days: number | null; made_person: boolean;
};
export type Orders = { card: string | null; online: boolean; rows: { id: number; product: string | null; amount: number; date: string; status: OrderStatus; status_label: string; reject_reason: string | null }[] };

const base = "/api/admin/site-registrations";
const post = <T>(path: string, body?: unknown) => apiFetch<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export const registrationsQuery = (waiting: boolean) => queryOptions({ queryKey: ["admin", "site", waiting], queryFn: () => apiFetch<Registration[]>(`${base}?waiting=${waiting}`) });
export const registrationQuery = (id: number) => queryOptions({ queryKey: ["admin", "site", "one", id], queryFn: () => apiFetch<RegistrationDetail>(`${base}/${id}`) });
export const receiptUrl = (id: number) => `${base}/${id}/receipt`;
export const accept = (id: number, person?: number) => post<RegistrationDetail>(`${base}/${id}/accept`, person ? { person_id: person } : undefined);
export const joinTo = (id: number, person: number) => post<RegistrationDetail>(`${base}/${id}/join`, { person_id: person });
export const approve = (id: number, body: { amount: number; package_id: number | null; days: number | null }) => post<RegistrationDetail>(`${base}/${id}/approve`, body);
export const reject = (id: number, reason: string) => post<RegistrationDetail>(`${base}/${id}/reject`, { reason });

export const ordersQuery = queryOptions({ queryKey: ["me", "orders"], queryFn: () => apiFetch<Orders>("/api/me/orders") });
export const cancelOrder = (id: number) => post<Orders>(`/api/me/orders/${id}/cancel`);
export const sendReceipt = (id: number, file: File) => uploadFile<Orders>(`/api/me/orders/${id}/receipt`, file);
