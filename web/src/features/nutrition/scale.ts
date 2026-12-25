import type { Target } from "./api";
import { MACROS, type Macro } from "./macros";
import { daySums, type DayMeals, type Item, itemSums, type Sums, type Week } from "./week";

/** Amounts a kitchen can measure: five grams, or half a spoon, slice or cup. */
const stepOf = (item: Item) => (item.unit_grams === 1 ? 5 : 0.5);
/** How far one food may go from its even share, so the plate stays the one the coach wrote. */
const LEAST = 0.4;
const MOST = 2.5;
/** Ten kilocalories off weigh as much as one gram off. */
const KCAL_PER_GRAM = 10;
/** What doubling a food costs, in squared grams: enough to spread a change over several foods. */
const STRAY = 2;
/** Closer than this, in grams, is on target. */
const NEAR = 3;

type Line = { item: Item; even: number; step: number; low: number; high: number; per: Sums };

const missOf = (sums: Sums, target: Target) => ((sums.kcal - target.calories) / KCAL_PER_GRAM) ** 2 + MACROS.reduce((cost, macro) => cost + (sums[macro] - target[macro]) ** 2, 0);
const plus = (sums: Sums, per: Sums, by: number): Sums => ({ kcal: sums.kcal + per.kcal * by, protein: sums.protein + per.protein * by, carbs: sums.carbs + per.carbs * by, fat: sums.fat + per.fat * by });
const strayOf = (line: Line, amount: number) => STRAY * ((amount - line.even) / line.even) ** 2;

/**
 * The day brought to its calories and its protein, carbs and fat together: first every known amount by one
 * share, then by single steps, one food up or two foods at once (more chicken, less rice), while it gets nearer.
 */
function scaleDay(day: DayMeals, target: Target): DayMeals {
	const now = daySums(day).kcal;
	if (now <= 0 || target.calories <= 0) return day;
	const lines: Line[] = [];
	const meals = day.meals.map((meal) => meal.map((given) => {
		const item = { ...given };
		if (item.amount === null || item.amount <= 0 || itemSums(item).kcal <= 0) return item;
		const step = stepOf(item);
		const even = (item.amount * target.calories) / now;
		item.amount = Math.max(step, Math.round(even / step) * step);
		lines.push({ item, even, step, low: Math.max(step, even * LEAST), high: Math.max(item.amount, even * MOST), per: itemSums({ ...item, amount: 1 }) });
		return item;
	}));
	let sums = daySums({ ...day, meals });
	let miss = missOf(sums, target);
	for (;;) {
		const moves = lines.flatMap((line) => [line.step, -line.step].flatMap((by) => {
			const amount = line.item.amount! + by;
			return amount < line.low || amount > line.high ? [] : [{ line, by, sums: plus(sums, line.per, by), stray: strayOf(line, amount) - strayOf(line, line.item.amount!) }];
		}));
		let gain = 0.01; // less than this is not worth another change
		let best: typeof moves = [];
		moves.forEach((one, at) => {
			const alone = miss - missOf(one.sums, target) - one.stray;
			if (alone > gain) [gain, best] = [alone, [one]];
			for (let k = at + 1; k < moves.length; k++) {
				const two = moves[k]!;
				if (two.line === one.line) continue;
				const both = miss - missOf(plus(one.sums, two.line.per, two.by), target) - one.stray - two.stray;
				if (both > gain) [gain, best] = [both, [one, two]];
			}
		});
		if (best.length === 0) return { ...day, meals };
		for (const { line, by } of best) line.item.amount! += by;
		sums = daySums({ ...day, meals });
		miss = missOf(sums, target);
	}
}

/** The same foods for someone else's figures. Free words and foods without calories stay as they are. */
export const scaleWeek = (week: Week, targetOf: (day: DayMeals) => Target): Week => ({ ...week, days: week.days.map((day) => scaleDay(day, targetOf(day))) });

/** What the day's own foods could not bring to target, in whole grams: more than zero is too much. */
export function offTarget(day: DayMeals, target: Target): { macro: Macro; grams: number }[] {
	const sums = daySums(day);
	return MACROS.map((macro) => ({ macro, grams: Math.round(sums[macro] - target[macro]) })).filter(({ grams }) => Math.abs(grams) > NEAR);
}
