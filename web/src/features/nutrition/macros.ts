import type { Target } from "./api";

export const MACROS = ["protein", "carbs", "fat"] as const;
export type Macro = (typeof MACROS)[number];
/** Kilocalories in a gram. */
const ENERGY: Record<Macro, number> = { protein: 4, carbs: 4, fat: 9 };

export type Slice = { macro: Macro; grams: number; kcal: number; percent: number; from: number; size: number };

/** Each macro's piece of the ring: where it starts and how long it is, out of 100. */
export function slices(target: Target): Slice[] {
	const total = MACROS.reduce((sum, macro) => sum + target[macro] * ENERGY[macro], 0) || 1;
	let from = 0;
	return MACROS.map((macro) => {
		const kcal = target[macro] * ENERGY[macro];
		const size = (kcal / total) * 100;
		const slice = { macro, grams: target[macro], kcal, percent: Math.round(size), from, size };
		from += size;
		return slice;
	});
}
