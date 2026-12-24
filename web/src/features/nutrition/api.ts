import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";
import { uploadFile } from "@/shared/upload";
import type { Food, Meal, Unit, Week } from "./week";

export type Day = { activity: number; change: number; protein: number; fat: number };
export type NutritionBody = { gender: "MALE" | "FEMALE"; age: number; height_cm: number; weight: number; body_fat: number | null; training: Day; rest: Day | null; note: string | null };
export type Target = { bmr: number; calories: number; protein: number; carbs: number; fat: number };
export type Result = { training: Target; rest: Target | null };
export type NutritionPlan = NutritionBody & { id: number; person_id: number; name: string; title: string; week: Week | null; program_id: number | null; date: string; iso: string; sent: boolean; result: Result };

const send = <T>(method: string, path: string, body?: unknown) => apiFetch<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });

/** BMR = weight × kilos + height × centimetres + age × years + base. */
export type Line = { weight: number; height: number; age: number; base: number };
/** The coach's own way of working a plan out, and what a new one starts from. */
export type Rules = {
	formula: { male: Line; female: Line; lean_bmr: boolean; lean_protein: boolean };
	training: Day; rest: Day; meals: Meal[]; note: string;
};
const RULES = "/api/admin/nutrition-rules";
export const rulesQuery = queryOptions({ queryKey: ["admin", "nutrition-rules"], queryFn: () => apiFetch<Rules>(RULES) });
export const saveRules = (rules: Rules) => send<Rules>("PUT", RULES, rules);
export const resetRules = () => send<Rules>("DELETE", RULES);

/** Newest first. */
export const nutritionQuery = (person: number) => queryOptions({ queryKey: ["admin", "nutrition", person], queryFn: () => apiFetch<NutritionPlan[]>(`/api/admin/students/${person}/nutrition`) });
/** The server does the arithmetic, so the form, the saved plan and the tests share one formula. */
export const previewQuery = (body: NutritionBody | null) =>
	queryOptions({ queryKey: ["nutrition-preview", body], queryFn: () => send<Result>("POST", "/api/admin/nutrition/preview", body), enabled: body !== null, retry: false, staleTime: Number.POSITIVE_INFINITY });
export const saveNutrition = (person: number, body: NutritionBody) => send<NutritionPlan>("POST", `/api/admin/students/${person}/nutrition`, body);
export const sendNutrition = (id: number) => send<{ message: string }>("POST", `/api/admin/nutrition/${id}/send`);
export const unsendNutrition = (id: number) => send<{ message: string }>("POST", `/api/admin/nutrition/${id}/unsend`);
export const myNutritionQuery = (id: number) => queryOptions({ queryKey: ["me", "nutrition", id], queryFn: () => apiFetch<NutritionPlan>(`/api/me/nutrition/${id}`) });
export const deleteNutrition = (id: number) => send<unknown>("DELETE", `/api/admin/nutrition/${id}`);

export const nutritionPlanQuery = (id: number) => queryOptions({ queryKey: ["admin", "nutrition", "plan", id], queryFn: () => getNutrition(id) });
export const getNutrition = (id: number) => apiFetch<NutritionPlan>(`/api/admin/nutrition/${id}`);
export const saveWeek = (id: number, body: { title: string; note: string | null; week: Week | null }) => send<NutritionPlan>("PUT", `/api/admin/nutrition/${id}/week`, body);
export const sendNutritionToMe = (id: number) => send<{ message: string }>("POST", `/api/admin/nutrition/${id}/send-me`);
export const weeksQuery = queryOptions({ queryKey: ["admin", "nutrition-weeks"], queryFn: () => apiFetch<{ id: number; name: string; title: string; date: string }[]>("/api/admin/nutrition/weeks") });

export const foodsQuery = queryOptions({ queryKey: ["admin", "foods"], queryFn: async () => (await apiFetch<Food[]>("/api/admin/foods")).sort((a, b) => a.name.localeCompare(b.name, "fa")) });
export const saveFood = (id: number | null, body: Omit<Food, "id">) => (id === null ? send<Food>("POST", "/api/admin/foods", body) : send<Food>("PUT", `/api/admin/foods/${id}`, body));
export const deleteFood = (id: number) => send<{ message: string }>("DELETE", `/api/admin/foods/${id}`);

export const FOODS_TABLE = "/api/admin/foods/table";
export const importFoods = (file: File) => uploadFile<{ message: string }>(FOODS_TABLE, file);
export const clearFoods = () => send<{ message: string }>("DELETE", "/api/admin/foods");

export type FoundFood = Omit<Food, "units">;
/** Mankan's public library, read by our server. */
export const lookupFood = (text: string, signal: AbortSignal) => apiFetch<FoundFood[]>(`/api/admin/foods/lookup?q=${encodeURIComponent(text)}`, { signal });
export const foodUnits = (id: number) => apiFetch<Unit[]>(`/api/admin/foods/lookup/${id}`);
