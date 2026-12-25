import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";
import { uploadFile } from "@/shared/upload";
import type { Equipment, Muscle } from "./groups";

export const SECTIONS = ["WARMUP", "MAIN", "CORE", "CARDIO"] as const;
export type Section = (typeof SECTIONS)[number];
export const SET_FIELDS = ["sets", "reps", "intensity", "weight", "tempo", "rest"] as const;
export type SetField = (typeof SET_FIELDS)[number];
export type SetLine = Record<SetField, string | null>;

export type Exercise = { id: number; name: string; image: number; active: boolean; used: number; moving: boolean; own_start: number; own_peak: number; muscles: Muscle[]; equipment: Equipment[] };
export type ExerciseGroups = Pick<Exercise, "muscles" | "equipment">;
export type WorkoutItem = {
	id: number;
	section: Section;
	exercise: Exercise | null;
	pair: Exercise | null;
	name: string | null;
	amount: string | null;
	pair_amount: string | null;
	speed: string | null;
	one_rm: string | null;
	note: string | null;
	sets: SetLine[];
};
export type WorkoutRow = { id: number; person_id: number; person_name: string; title: string; date: string; iso: string; sent: boolean; items: number };
export type Workout = WorkoutRow & {
	rest_between: string | null;
	note: string | null;
	item_list: WorkoutItem[];
	today: string;
	days: { date: string; iso: string; done: number[] }[];
};
export type Message = { message: string };

const send = <T>(method: string, path: string, body?: unknown) => apiFetch<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });

export const exercisesQuery = queryOptions({ queryKey: ["admin", "exercises"], queryFn: () => apiFetch<Exercise[]>("/api/admin/exercises") });
export const createExercise = (name: string, groups?: ExerciseGroups) => send<Exercise>("POST", "/api/admin/exercises", { name, ...groups });
export const patchExercise = (id: number, body: { name?: string; active?: boolean } & Partial<ExerciseGroups>) => send<Exercise>("PATCH", `/api/admin/exercises/${id}`, body);
export const deleteExercise = (id: number) => send<Message>("DELETE", `/api/admin/exercises/${id}`);
export const setExerciseImage = (id: number, file: File) => uploadFile<Exercise>(`/api/admin/exercises/${id}/image`, file);
export const exerciseImage = (exercise: Pick<Exercise, "id" | "image">) => (exercise.image ? `/api/exercises/${exercise.id}/image?v=${exercise.image}` : null);
/** One still frame of a few kilobytes: what a list shows instead of the moving picture. */
export const exerciseThumb = (exercise: Pick<Exercise, "id" | "image">) => (exercise.image ? `/api/exercises/${exercise.id}/image?small=true&v=${exercise.image}` : null);

/** The two ends of a movement, as the PDF prints them. */
export const ENDS = ["start", "peak"] as const;
export type End = (typeof ENDS)[number];
export const setExerciseEnd = (id: number, end: End, file: File) => uploadFile<Exercise>(`/api/admin/exercises/${id}/ends/${end}`, file);
export const clearExerciseEnd = (id: number, end: End) => send<Exercise>("DELETE", `/api/admin/exercises/${id}/ends/${end}`);
export const endImage = (exercise: Exercise, end: End) => `/api/admin/exercises/${exercise.id}/ends/${end}?v=${exercise.image}-${exercise[end === "start" ? "own_start" : "own_peak"]}`;

export type SharedWorkout = Pick<Workout, "title" | "date" | "rest_between" | "note" | "item_list">;
export const sharedWorkoutQuery = (code: string) => queryOptions({ queryKey: ["shared", "workout", code], queryFn: () => apiFetch<SharedWorkout>(`/api/shared/workouts/${encodeURIComponent(code)}`), retry: false });
export const sharedImage = (code: string, exercise: Pick<Exercise, "id" | "image">) => (exercise.image ? `/api/shared/workouts/${encodeURIComponent(code)}/exercises/${exercise.id}/image?v=${exercise.image}` : null);

export const workoutsQuery = queryOptions({ queryKey: ["admin", "workouts"], queryFn: () => apiFetch<WorkoutRow[]>("/api/admin/workouts") });
export const workoutQuery = (id: number) => queryOptions({ queryKey: ["admin", "workout", id], queryFn: () => apiFetch<Workout>(`/api/admin/workouts/${id}`) });
export const createWorkout = (body: { person_id: number; title: string }) => send<Workout>("POST", "/api/admin/workouts", body);
export const saveWorkout = (id: number, body: unknown) => send<Workout>("PUT", `/api/admin/workouts/${id}`, body);
export const copyWorkout = (id: number, personId: number) => send<Workout>("POST", `/api/admin/workouts/${id}/copy`, { person_id: personId });
export const sendWorkout = (id: number) => send<Message>("POST", `/api/admin/workouts/${id}/send`);
export const unsendWorkout = (id: number) => send<Message>("POST", `/api/admin/workouts/${id}/unsend`);
export const deleteWorkout = (id: number) => send<Message>("DELETE", `/api/admin/workouts/${id}`);

export const myWorkoutQuery = (id: number) => queryOptions({ queryKey: ["me", "workout", id], queryFn: () => apiFetch<Workout>(`/api/me/workouts/${id}`) });
export const tickItem = (id: number, itemId: number, done: boolean) => send<Workout>("PUT", `/api/me/workouts/${id}/tick`, { item_id: itemId, done });

export type ExerciseRecord = { id: number; exercise_id: number; exercise: string; weight: number; reps: number; one_rm: number; date: string; by_student: boolean };
export type RecordBody = { exercise_id: number; weight: number; reps: number; recorded_on: string };
/** Newest first, so the first one of an exercise is the one that counts. */
export const recordsQuery = (person: number) => queryOptions({ queryKey: ["admin", "records", person], queryFn: () => apiFetch<ExerciseRecord[]>(`/api/admin/students/${person}/records`) });
export const myRecordsQuery = queryOptions({ queryKey: ["me", "records"], queryFn: () => apiFetch<ExerciseRecord[]>("/api/me/records") });
export const addRecord = (person: number, body: RecordBody) => send<ExerciseRecord>("POST", `/api/admin/students/${person}/records`, body);
export const addMyRecord = (body: RecordBody) => send<ExerciseRecord>("POST", "/api/me/records", body);
export const deleteRecord = (id: number) => send<Message>("DELETE", `/api/admin/records/${id}`);

export function newestOf(records: readonly ExerciseRecord[]): Map<number, ExerciseRecord> {
	const newest = new Map<number, ExerciseRecord>();
	for (const row of records) if (!newest.has(row.exercise_id)) newest.set(row.exercise_id, row);
	return newest;
}
