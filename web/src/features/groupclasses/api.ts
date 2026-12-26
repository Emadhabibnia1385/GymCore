import { queryOptions } from "@tanstack/react-query";
import { apiFetch } from "@/shared/api";

type Base = {
	id: number; title: string; place: string | null; note: string | null; iso: string; date: string; weekday: string; start: string; minutes: number;
	capacity: number; booked: number; waiting: number; cancel_hours: number; cancelled: boolean; started: boolean;
};
export type MyClass = Base & { mine: "BOOKED" | "WAITING" | null; queue: number | null; may_cancel: boolean; came: boolean };
export type Guest = { person_id: number; name: string; came: boolean };
export type GroupClass = Base & { guests: Guest[]; queue: Guest[] };
export type ClassBody = { title: string; day: string; start: string; minutes: number; capacity: number; cancel_hours: number; place: string | null; note: string | null };
export type Arrival = { title: string; time: string; again: boolean; note: string | null };
type Done = { message: string };

const A = "/api/admin/group-classes";
const M = "/api/me/group-classes";
const send = <T>(method: string, path: string, body?: unknown) => apiFetch<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });

export const myClassesQuery = queryOptions({ queryKey: ["me", "group-classes"], queryFn: () => apiFetch<MyClass[]>(M), refetchInterval: 60_000 });
export const bookClass = (id: number) => send<{ message: string; row: MyClass }>("POST", `${M}/${id}/book`);
export const cancelBooking = (id: number) => send<{ message: string; row: MyClass }>("POST", `${M}/${id}/cancel`);
export const arrive = (code: string) => send<Arrival[]>("POST", "/api/me/door", { code });

export const groupClassesQuery = queryOptions({ queryKey: ["admin", "group-classes"], queryFn: () => apiFetch<GroupClass[]>(A), refetchInterval: 60_000 });
export const saveClass = (id: number | null, body: ClassBody, weeks: number) => (id === null ? send<Done>("POST", A, { ...body, weeks }) : send<GroupClass>("PUT", `${A}/${id}`, body));
export const callOff = (id: number) => send<GroupClass>("POST", `${A}/${id}/call-off`);
export const deleteClass = (id: number) => send<Done>("DELETE", `${A}/${id}`);
export const setCame = (id: number, person: number, came: boolean) => send<GroupClass>("PUT", `${A}/${id}/guests/${person}`, { came });
export const removeGuest = (id: number, person: number) => send<GroupClass>("DELETE", `${A}/${id}/guests/${person}`);
export const doorQuery = queryOptions({ queryKey: ["admin", "door"], queryFn: () => apiFetch<{ code: string; left: number; qr: string }>("/api/admin/door"), refetchInterval: (query) => (query.state.data ? (query.state.data.left + 1) * 1000 : 5_000), refetchIntervalInBackground: true, staleTime: 0, gcTime: 0 });
