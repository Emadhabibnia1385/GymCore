import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { Food } from "./week";

const f = t.nutrition.food;

/** «۱۵۵ کیلوکالری در ۱۰۰ گرم · هر عدد ۵۰ گرم · هر لیوان ۱۳۵ گرم» */
export const describeFood = (food: Food) =>
	[
		food.kcal === null ? t.nutrition.week.noFigures : fill(f.kcalPer100, { n: formatNumber(food.kcal) }),
		...food.units.slice(0, 3).map((unit) => fill(f.unitWeighs, { unit: unit.name, n: formatNumber(unit.grams) })),
	].join(" · ");

/** Arabic letters and half-spaces must not hide a food from the search. */
export const sameText = (text: string) => text.replaceAll("ي", "ی").replaceAll("ك", "ک").replace(/[\s\u200c]+/g, "").toLowerCase();

/** The bank holds thousands: names that begin with the words come first, shorter ones before longer. */
export function findFoods(foods: readonly Food[], text: string, limit = 30): Food[] {
	const wanted = sameText(text);
	return foods
		.map((food) => ({ food, name: sameText(food.name) }))
		.filter(({ name }) => name.includes(wanted))
		.sort((a, b) => Number(b.name.startsWith(wanted)) - Number(a.name.startsWith(wanted)) || a.name.length - b.name.length)
		.slice(0, limit)
		.map(({ food }) => food);
}
