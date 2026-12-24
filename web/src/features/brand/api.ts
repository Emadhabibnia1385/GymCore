import { queryOptions } from "@tanstack/react-query";
import { ApiError, apiFetch } from "@/shared/api";

export type ContactKind = "website" | "instagram" | "telegram" | "bale" | "phone" | "email" | "whatsapp" | "eitaa" | "rubika" | "youtube" | "aparat" | "linkedin" | "address" | "other";
/** The faint mark behind a PDF; strength 1 is barely there, 3 is clear. */
export type PdfBack = { kind: "brand" | "text" | "image" | "none"; text: string; strength: number };
/** Pages of the student's menu the coach may take out. */
export type Section = "order" | "courses" | "programs" | "payments" | "progress" | "calories";
export type Brand = {
	name: string; title: string; wide: boolean; icon: boolean; version: number;
	/** «#rrggbb»; empty is the product's own. */
	accent: string;
	/** Empty: the panel's own words. */
	login_title: string; login_text: string;
	hidden: Section[];
	/** In the coach's order; a postal address has no url. */
	contacts: { kind: ContactKind; title: string; label: string; url: string }[];
	slogan: string;
	back: PdfBack;
	back_image: boolean;
};
export type LogoKind = "wide" | "icon" | "pdf";

// What shows until the server answers (and if it can't): the product's own name, in English.
export const DEFAULT_BRAND: Brand = { name: "GymCore", title: "GymCore", wide: false, icon: false, version: 0, accent: "", login_title: "", login_text: "", hidden: [], contacts: [], slogan: "", back: { kind: "brand", text: "", strength: 2 }, back_image: false };

// The brand of the last visit, so a gym's own colour is there from the first paint.
const KEPT = "gymcore-brand";
function kept(): Brand {
	try {
		return { ...DEFAULT_BRAND, ...(JSON.parse(localStorage.getItem(KEPT) ?? "{}") as Partial<Brand>) };
	} catch {
		return DEFAULT_BRAND;
	}
}
async function fetchBrand(): Promise<Brand> {
	const brand = await apiFetch<Brand>("/api/brand");
	try {
		localStorage.setItem(KEPT, JSON.stringify(brand));
	} catch {
		// storage is closed: the next visit starts from the defaults
	}
	return brand;
}

export const brandQuery = queryOptions({
	queryKey: ["brand"],
	queryFn: fetchBrand,
	staleTime: 5 * 60_000,
	placeholderData: kept,
});

export const logoUrl = (kind: LogoKind, brand: Brand) => `/api/brand/logo/${kind}?v=${brand.version}`;
export const iconUrl = (size: "192" | "180", brand: Brand) => `/api/brand/icon/${size}?v=${brand.version}`;

export type BrandChange = Partial<Pick<Brand, "name" | "title" | "accent" | "login_title" | "login_text" | "hidden" | "slogan" | "back">> & { contacts?: { kind: ContactKind; title: string; value: string }[] };
export const SAMPLE_PDF = "/api/admin/brand/sample.pdf";
/** Only what is sent changes. */
export const saveBrand = (body: BrandChange) =>
	apiFetch<Brand>("/api/admin/brand", { method: "PUT", body: JSON.stringify(body) });
export const removeLogo = (kind: LogoKind) => apiFetch<Brand>(`/api/admin/brand/logo/${kind}`, { method: "DELETE" });

/** The logo is a file, so multipart rather than JSON. */
export async function uploadLogo(kind: LogoKind, file: File): Promise<Brand> {
	const form = new FormData();
	form.set("file", file);
	const response = await fetch(`/api/admin/brand/logo/${kind}`, { method: "POST", body: form, credentials: "same-origin" });
	if (!response.ok) {
		const error = (await response.json().catch(() => null)) as { detail?: unknown } | null;
		throw new ApiError(response.status, typeof error?.detail === "string" ? error.detail : "مشکلی پیش آمد؛ دوباره امتحان کن.");
	}
	return (await response.json()) as Brand;
}
