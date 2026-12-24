import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";
import { uploadFile } from "@/shared/upload";

export type Place = "HOME" | "ORDER" | "LOGIN";
export type Slide = { id: number; title: string; text: string | null; button: string | null; link: string | null; image: number };
export type BannerBody = { place: Place; title: string; text: string | null; button: string | null; link: string | null; active: boolean };
export type Banner = Slide & BannerBody;

const base = "/api/admin/banners";
const send = <T>(path: string, method: string, body?: unknown) => apiFetch<T>(`${base}${path}`, { method, body: body === undefined ? undefined : JSON.stringify(body) });

export const slidesQuery = (place: Place) => queryOptions({ queryKey: ["banners", place], queryFn: () => apiFetch<Slide[]>(`/api/banners?place=${place}`), staleTime: 300_000 });
export const bannersQuery = queryOptions({ queryKey: ["admin", "banners"], queryFn: () => apiFetch<Banner[]>(base) });
export const slideImage = (slide: Slide) => (slide.image ? `/api/banners/${slide.id}/image?v=${slide.image}` : null);
export const draftImage = (slide: Slide) => (slide.image ? `${base}/${slide.id}/image?v=${slide.image}` : null);

export const saveBanner = (id: number | null, body: BannerBody) => send<Banner>(id ? `/${id}` : "", id ? "PUT" : "POST", body);
export const setImage = (id: number, file: File) => uploadFile<Banner>(`${base}/${id}/image`, file);
export const moveBanner = (id: number, direction: -1 | 1) => send<Banner[]>(`/${id}/move`, "POST", { direction });
export const deleteBanner = (id: number) => send<Banner[]>(`/${id}`, "DELETE");
