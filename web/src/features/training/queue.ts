import type { LoggedSet } from "./api";

/** One press on the gym floor: a set as lifted, or (`value: null`) a set taken back. */
export type Op = { item: number; exercise: number; no: number; value: { reps: number; weight: number | null } | null };
export type Shown = { item: number; exercise: number; no: number; reps: number; weight: number | null; record: boolean; sent: boolean };

export const sameSet = (a: Pick<Op, "item" | "exercise" | "no">, b: Pick<Op, "item" | "exercise" | "no">) => a.item === b.item && a.exercise === b.exercise && a.no === b.no;

/** The newest word about a set replaces the older one, so a correction is never sent before a mistake. */
export const withOp = (ops: readonly Op[], op: Op): Op[] => [...ops.filter((one) => !sameSet(one, op)), op];

/** What the server has, with what has not reached it yet on top. */
export function shownSets(sets: readonly LoggedSet[], ops: readonly Op[]): Shown[] {
	const kept = sets
		.map((set) => ({ item: set.item_id ?? 0, exercise: set.exercise_id, no: set.set_no, reps: set.reps, weight: set.weight, record: set.is_record, sent: true }))
		.filter((set) => !ops.some((op) => sameSet(op, set)));
	return [...kept, ...ops.flatMap((op) => (op.value ? [{ item: op.item, exercise: op.exercise, no: op.no, ...op.value, record: false, sent: false }] : []))];
}

const keyOf = (session: number) => `gymcore-live-${session}`;

export function readOps(session: number): Op[] {
	try {
		const found: unknown = JSON.parse(localStorage.getItem(keyOf(session)) ?? "[]");
		return Array.isArray(found) ? (found as Op[]) : [];
	} catch {
		return [];
	}
}

export function writeOps(session: number, ops: readonly Op[]): void {
	try {
		if (ops.length) localStorage.setItem(keyOf(session), JSON.stringify(ops));
		else localStorage.removeItem(keyOf(session));
	} catch { /* a private window has no storage: the sets still wait in memory */ }
}
