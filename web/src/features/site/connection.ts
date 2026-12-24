import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";

const base = "/api/admin/site-connection";
export type Connection = { panel_url: string; ready: boolean; fixed: boolean; last_form: string | null };
export const connectionQuery = queryOptions({ queryKey: ["admin", "site-connection"], queryFn: () => apiFetch<Connection>(base) });
export const makeKey = () => apiFetch<{ key: string }>(`${base}/key`, { method: "POST" });
export const PLUGIN_URL = `${base}/plugin`;
/** An empty answer, so not through apiFetch, which reads JSON. */
export async function removeKey(): Promise<void> {
	const response = await fetch(`${base}/key`, { method: "DELETE", credentials: "same-origin" });
	if (!response.ok) throw new Error(String(response.status));
}
