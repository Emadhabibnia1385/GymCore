import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";
import { uploadFile } from "@/shared/upload";
import { formatNumber } from "@/shared/format";
import { t } from "@/strings";

export const SIZES = ["weight", "chest", "waist", "abdomen", "hip", "thigh", "calf", "biceps", "wrist", "neck", "shoulder", "forearm", "body_fat"] as const;
export type Size = (typeof SIZES)[number];
export type Sizes = Record<Size, number | null>;
export const unitOf = (size: Size) => (size === "weight" ? t.body.units.weight : size === "body_fat" ? t.body.units.fat : t.body.units.size);
export const withUnit = (value: number, size: Size) => `${formatNumber(value)} ${unitOf(size)}`;
export type BodyProfile = {
	gender: "MALE" | "FEMALE" | null;
	birth_date: string | null;
	height_cm: number | null;
	job: string | null;
	goal: string | null;
	injuries: string | null;
	description: string | null;
	age: number | null;
};
export type Measurement = Sizes & { id: number; date: string; iso: string; photos: { slot: number; version: string }[]; by_student: boolean };
export type Progress = { name: string; profile: BodyProfile; measurements: Measurement[] };

const send = <T>(method: string, path: string, body?: unknown) => apiFetch<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });

export const bodyQuery = (id: number) => queryOptions({ queryKey: ["admin", "body", id], queryFn: () => apiFetch<Progress>(`/api/admin/students/${id}/body`) });
export const myBodyQuery = queryOptions({ queryKey: ["me", "body"], queryFn: () => apiFetch<Progress>("/api/me/body") });
export const saveProfile = (id: number, body: Omit<BodyProfile, "age">) => send<Progress>("PUT", `/api/admin/students/${id}/body`, body);
export const saveMeasurement = (person: number, id: number | null, body: Sizes & { measured_on: string }) =>
	id === null ? send<Measurement>("POST", `/api/admin/students/${person}/measurements`, body) : send<Measurement>("PUT", `/api/admin/measurements/${id}`, body);
export const deleteMeasurement = (id: number) => send<unknown>("DELETE", `/api/admin/measurements/${id}`);
export const setPhoto = (id: number, slot: number, file: File) => uploadFile<Measurement>(`/api/admin/measurements/${id}/photos/${slot}`, file);
export const removePhoto = (id: number, slot: number) => send<Measurement>("DELETE", `/api/admin/measurements/${id}/photos/${slot}`);
/** Where a photo is read from: the coach's address or the student's own. */
export const photoUrl = (base: "/api/admin" | "/api/me", id: number, photo: { slot: number; version: string }) => `${base}/measurements/${id}/photos/${photo.slot}?v=${photo.version}`;
