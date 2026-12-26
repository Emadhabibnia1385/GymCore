import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";

const base = "/api/admin/api-keys";
export type Key = {
	id: number; name: string; hint: string; person_id: number; person: string; coach: boolean; can_write: boolean;
	created: string; expires: string | null; expired: boolean; last_used: string | null;
};
export type NewKey = { name: string; can_write: boolean; days: number | null; person_id: number | null };

export const keysQuery = queryOptions({ queryKey: ["admin", "api-keys"], queryFn: () => apiFetch<Key[]>(base) });
export const createKey = (body: NewKey) => apiFetch<{ id: number; key: string; message: string }>(base, { method: "POST", body: JSON.stringify(body) });
export const deleteKey = (id: number) => apiFetch<{ message: string }>(`${base}/${id}`, { method: "DELETE" });
export const OPENAPI_PATH = "/api/openapi.json";
export const GUIDE_PATH = "/api/guide.md";
