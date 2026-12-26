import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";

export type Kind = "WATER" | "STEPS" | "STRETCH" | "WALK" | "CUSTOM";
export type Habit = { id: number; kind: Kind; title: string; unit: string | null; target: number; most: number; by_coach: boolean; today: number; yesterday: number };
export type Habits = { on: boolean; habits: Habit[]; days: { iso: string; date: string; done: number; total: number }[]; streak: number; best: number; badges: { days: number; earned: boolean }[] };
export type Preset = { kind: Kind; title: string; unit: string; target: number; most: number };
export type HabitBody = { kind: Kind; target: number | null; title: string | null; unit: string | null };
export type Metric = "TRAINING_DAYS" | "STEPS" | "HABIT_DAYS";
export type Challenge = {
	id: number; title: string; description: string | null; metric: Metric; goal: number | null; starts: string; ends: string; starts_iso: string; ends_iso: string;
	state: "coming" | "running" | "over"; joined: boolean; members: number; table: { place: number; name: string; score: number; reached: boolean; me: boolean }[];
};
export type Challenges = { on: boolean; rows: Challenge[] };
export type ChallengeBody = { title: string; metric: Metric; starts_on: string; ends_on: string; goal: number | null; description: string | null };

const send = <T>(method: string, path: string, body?: unknown) => apiFetch<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });
const A = "/api/admin";
const M = "/api/me";

export const myHabitsQuery = queryOptions({ queryKey: ["me", "habits"], queryFn: () => apiFetch<Habits>(`${M}/habits`) });
export const habitsOfQuery = (person: number) => queryOptions({ queryKey: ["admin", "habits", person], queryFn: () => apiFetch<Habits>(`${A}/students/${person}/habits`) });
export const presetsQuery = queryOptions({ queryKey: ["habit-presets"], queryFn: () => apiFetch<Preset[]>(`${M}/habits/presets`), staleTime: Number.POSITIVE_INFINITY });
/** `person` is set when the coach gives the habit. */
export const addHabit = (body: HabitBody, person?: number) => send<Habits>("POST", person ? `${A}/students/${person}/habits` : `${M}/habits`, body);
export const removeHabit = (id: number, person?: number) => send<Habits>("DELETE", person ? `${A}/students/${person}/habits/${id}` : `${M}/habits/${id}`);
export const logHabit = (id: number, amount: number, day: string | null) => send<Habits>("PUT", `${M}/habits/${id}/log`, { amount, day });
export const switchHabits = (on: boolean) => send<{ message: string }>("PUT", `${A}/habits/switch`, { on });

export const myChallengesQuery = queryOptions({ queryKey: ["me", "challenges"], queryFn: () => apiFetch<Challenges>(`${M}/challenges`) });
export const challengesQuery = queryOptions({ queryKey: ["admin", "challenges"], queryFn: () => apiFetch<Challenges>(`${A}/challenges`) });
export const takePart = (id: number, joins: boolean) => send<Challenges>("POST", `${M}/challenges/${id}/${joins ? "join" : "leave"}`);
export const saveChallenge = (id: number | null, body: ChallengeBody) => (id === null ? send<Challenges>("POST", `${A}/challenges`, body) : send<Challenges>("PUT", `${A}/challenges/${id}`, body));
export const deleteChallenge = (id: number) => send<{ message: string }>("DELETE", `${A}/challenges/${id}`);
