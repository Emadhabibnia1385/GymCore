import { queryOptions } from "@tanstack/react-query";
import type { Workout } from "@/features/workouts/api";
import { apiFetch } from "@/shared/api";

export type LoggedSet = { id: number; item_id: number | null; exercise_id: number; name: string; set_no: number; weight: number | null; reps: number; is_record: boolean };
export type Slot = { no: number; reps: string | null; weight: string | null; kilos: (number | null)[]; rest: number | null };
export type Last = { date: string; sets: { weight: number | null; reps: number }[] };
export type Totals = { minutes: number; sets: number; exercises: number; volume: number; records: number };
export type Progress = { sets: LoggedSet[]; totals: Totals; done: number[] };
export type Live = Progress & { id: number; started: string; workout: Workout; plan: Record<string, Slot[]>; last: Record<string, Last> };
export type TrainingRow = { id: number; title: string; date: string; iso: string; effort: number | null; note: string | null; totals: Totals };
export type Training = TrainingRow & { sets: LoggedSet[] };
export type OpenTraining = { id: number | null; workout_id: number | null; title: string | null };

const M = "/api/me/training";
const send = <T>(method: string, path: string, body?: unknown) => apiFetch<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });

// Starting a workout that is already running goes back to it, so this may be asked again safely. It
// is read once: the answers to each set keep it up to date.
export const liveQuery = (workout: number) => queryOptions({
	queryKey: ["live", workout], queryFn: () => send<Live>("POST", M, { workout_id: workout }),
	staleTime: Number.POSITIVE_INFINITY, gcTime: 0, refetchOnWindowFocus: false, refetchOnReconnect: false,
});
export const openTrainingQuery = queryOptions({ queryKey: ["me", "training", "open"], queryFn: () => apiFetch<OpenTraining>(`${M}/open`) });
export const myTrainingsQuery = queryOptions({ queryKey: ["me", "training", "list"], queryFn: () => apiFetch<TrainingRow[]>(M) });
export const myTrainingQuery = (id: number) => queryOptions({ queryKey: ["me", "training", "one", id], queryFn: () => apiFetch<Training>(`${M}/${id}`) });
export const trainingsOfQuery = (person: number) => queryOptions({ queryKey: ["admin", "training", person], queryFn: () => apiFetch<Training[]>(`/api/admin/students/${person}/training`) });

export const putSet = (id: number, body: { item_id: number; exercise_id: number; set_no: number; reps: number; weight: number | null }) => send<Progress>("PUT", `${M}/${id}/sets`, body);
export const deleteSet = (id: number, set: number) => send<Progress>("DELETE", `${M}/${id}/sets/${set}`);
export const finishTraining = (id: number, body: { effort: number | null; note: string | null }) => send<Training>("POST", `${M}/${id}/finish`, body);
export const discardTraining = (id: number) => send<{ message: string }>("DELETE", `${M}/${id}`);
