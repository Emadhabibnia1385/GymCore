import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";

export type QuestionKind = "TEXT" | "LONG" | "CHOICE" | "MULTI";
export type ProductBody = { title: string; description: string | null; price: number; package_id: number | null; days: number | null; active: boolean };
export type Product = ProductBody & { id: number };
export type QuestionBody = { label: string; kind: QuestionKind; options: string[]; required: boolean; active: boolean };
export type Question = QuestionBody & { id: number };
export type Catalog = { products: Product[]; questions: Question[] };
export type Kind = "products" | "questions";

const base = "/api/admin/catalog";
export const catalogQuery = queryOptions({ queryKey: ["admin", "catalog"], queryFn: () => apiFetch<Catalog>(base) });
export const saveRow = (kind: Kind, id: number | null, body: ProductBody | QuestionBody) => apiFetch<Catalog>(`${base}/${kind}${id ? `/${id}` : ""}`, { method: id ? "PUT" : "POST", body: JSON.stringify(body) });
export const deleteRow = (kind: Kind, id: number) => apiFetch<Catalog>(`${base}/${kind}/${id}`, { method: "DELETE" });
export const moveRow = (kind: Kind, id: number, direction: -1 | 1) => apiFetch<Catalog>(`${base}/${kind}/${id}/move`, { method: "POST", body: JSON.stringify({ direction }) });
