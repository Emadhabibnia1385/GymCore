import type { WorkoutRow } from "./api";

export type StudentRow = { id: string; name: string; programs: number; drafts: number; iso: string; date: string; status: "draft" | "sent" };

/** One row per student, by id and never by name: how many programs, and the newest one's day. */
export function byStudent(rows: WorkoutRow[]): StudentRow[] {
	const students = new Map<number, StudentRow>();
	for (const row of rows) {
		const known = students.get(row.person_id) ?? { id: String(row.person_id), name: row.person_name, programs: 0, drafts: 0, iso: "", date: "", status: "sent" };
		const newest = row.iso > known.iso ? { iso: row.iso, date: row.date } : {};
		const drafts = known.drafts + (row.sent ? 0 : 1);
		students.set(row.person_id, { ...known, ...newest, programs: known.programs + 1, drafts, status: drafts ? "draft" : "sent" });
	}
	return [...students.values()];
}
