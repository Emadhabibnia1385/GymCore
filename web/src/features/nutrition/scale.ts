import { daySums, type DayMeals, type Item, itemSums, type Week } from "./week";

/** Amounts a kitchen can measure: five grams, or half a spoon, slice or cup. */
const stepOf = (item: Item) => (item.unit_grams === 1 ? 5 : 0.5);

/** The day with every known amount changed by one share, then nudged by single steps onto the target. */
function scaleDay(day: DayMeals, target: number): DayMeals {
	const now = daySums(day).kcal;
	if (now <= 0 || target <= 0) return day;
	const counts = (item: Item) => item.amount !== null && item.amount > 0 && itemSums(item).kcal > 0;
	const meals = day.meals.map((meal) => meal.map((item) => {
		if (!counts(item)) return { ...item };
		const step = stepOf(item);
		return { ...item, amount: Math.max(step, Math.round((item.amount! * target) / now / step) * step) };
	}));
	const items = meals.flat().filter(counts);
	const nudged = new Set<Item>();
	let missing = target - daySums({ ...day, meals }).kcal;
	// Each food moves one step at most, so no single one carries the whole difference.
	while (nudged.size < items.length) {
		let best: { item: Item; amount: number; left: number } | null = null;
		for (const item of items) {
			if (nudged.has(item)) continue;
			const amount = item.amount! + Math.sign(missing) * stepOf(item);
			if (amount <= 0) continue;
			const left = missing - (itemSums({ ...item, amount }).kcal - itemSums(item).kcal);
			if (Math.abs(left) < Math.abs(best?.left ?? missing)) best = { item, amount, left };
		}
		if (!best) break;
		best.item.amount = best.amount;
		nudged.add(best.item);
		missing = best.left;
	}
	return { ...day, meals };
}

/** The same foods for someone else's calories. Free words and foods without calories stay as they are. */
export const scaleWeek = (week: Week, targetOf: (day: DayMeals) => number): Week => ({ ...week, days: week.days.map((day) => scaleDay(day, targetOf(day))) });
