import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";

export type Part = { key: string; title: string; state: "ok" | "off" | "bad"; detail: string; minutes_ago: number | null };
export type System = {
	version: string;
	problems: number;
	parts: Part[];
	failed: { id: number; student: string | null; date: string; text: string }[];
	failed_total: number;
};

export const systemQuery = queryOptions({ queryKey: ["admin", "system"], queryFn: () => apiFetch<System>("/api/admin/system"), staleTime: 60_000 });
export const EXPORT_URL = "/api/admin/export";
