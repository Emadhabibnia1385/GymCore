import type { Measurement } from "@/features/body/api";
import type { Goal } from "./api";

export type PathStep = { iso: string; planned: number; actual: number | null };

/** The goal's line beside what was measured, day by day; a day with no measurement has none. */
export function pathSteps(goal: Goal, rows: readonly Measurement[]): PathStep[] {
	return goal.path.map(({ iso, value }) => {
		const measured = rows.filter((row) => row.iso === iso && row[goal.metric] !== null).at(-1)?.[goal.metric] ?? null;
		return { iso, planned: value, actual: iso === goal.start_iso ? goal.start : measured };
	});
}
