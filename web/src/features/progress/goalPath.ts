import type { Measurement, Size } from "@/features/body/api";
import type { Goal } from "./api";

export type PathStep = { iso: string; planned: number; actual: number | null };

/** The goal's line beside what was measured, day by day; a day with no measurement has none. */
export function pathSteps(goal: Goal, rows: readonly Measurement[]): PathStep[] {
	return goal.path.map(({ iso, value }) => {
		const measured = rows.filter((row) => row.iso === iso && row[goal.metric] !== null).at(-1)?.[goal.metric] ?? null;
		return { iso, planned: value, actual: iso === goal.start_iso ? goal.start : measured };
	});
}

/** The newest value of a measure and its change from the one before; no date when it is the first. */
export function lastChange(rows: readonly Measurement[], size: Size): { latest: number; change: number; date: string | null } | null {
	const measured = rows.filter((row) => row[size] !== null);
	const last = measured.at(-1);
	if (!last) return null;
	const before = measured.at(-2);
	return { latest: last[size]!, change: before ? Math.round((last[size]! - before[size]!) * 10) / 10 : 0, date: before?.date ?? null };
}
