import { t } from "@/strings";
import { ApiError } from "./api";

/** Send one file as multipart; the browser writes the boundary, so no Content-Type here. */
export async function uploadFile<T>(path: string, file: File, fields: Record<string, string> = {}): Promise<T> {
	const form = new FormData();
	form.set("file", file);
	for (const [name, value] of Object.entries(fields)) form.set(name, value);
	const response = await fetch(path, { method: "POST", body: form, credentials: "same-origin" });
	if (!response.ok) {
		const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
		throw new ApiError(response.status, typeof body?.detail === "string" ? body.detail : t.errors.generic);
	}
	return (await response.json()) as T;
}
