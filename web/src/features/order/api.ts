import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";
import { uploadFile } from "@/shared/upload";

export type Answers = Record<number, string | string[]>;
export type OrderForm = {
	title: string;
	text: string;
	products: { id: number; title: string; description: string | null; price: number }[];
	questions: { id: number; label: string; kind: "TEXT" | "LONG" | "CHOICE" | "MULTI"; options: string[]; required: boolean }[];
	known: Facts;
	ask_phone: boolean;
};
export type Facts = { gender: "MALE" | "FEMALE" | null; birth_date: string | null; height_cm: number | null; job: string | null; weight: number | null };
export type OrderBody = Facts & { product_id: number; phone: string | null; sizes: Record<string, number | null>; answers: Answers; coupon: string | null };

export type Quote = { code: string; price: number; discount: number; total: number };

export const quoteQuery = (product: number, code: string) => queryOptions({ queryKey: ["me", "quote", product, code], queryFn: () => apiFetch<Quote>("/api/me/orders/quote", { method: "POST", body: JSON.stringify({ product_id: product, code }) }), retry: false });

export const orderFormQuery = queryOptions({ queryKey: ["me", "order-form"], queryFn: () => apiFetch<OrderForm>("/api/me/order-form") });

/** The order first; the photos join it after, so a failed photo never loses the order. */
export async function placeOrder(body: OrderBody, photos: (File | null)[]): Promise<{ photosFailed: boolean }> {
	const { id } = await apiFetch<{ id: number }>("/api/me/orders", { method: "POST", body: JSON.stringify(body) });
	const sent = await Promise.allSettled(photos.map((file, index) => (file ? uploadFile<unknown>(`/api/me/orders/${id}/photos/${index + 1}`, file) : null)));
	return { photosFailed: sent.some((one) => one.status === "rejected") };
}
