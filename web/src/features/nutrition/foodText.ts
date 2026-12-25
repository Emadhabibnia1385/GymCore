import { formatNumber } from "@/shared/format";
import { bestMatches } from "@/shared/search";
import { fill, t } from "@/strings";
import type { Food } from "./week";

const f = t.nutrition.food;

/** «۱۵۵ کیلوکالری در ۱۰۰ گرم · هر عدد ۵۰ گرم · هر لیوان ۱۳۵ گرم» */
export const describeFood = (food: Food) =>
	[
		food.kcal === null ? t.nutrition.week.noFigures : fill(f.kcalPer100, { n: formatNumber(food.kcal) }),
		...food.units.slice(0, 3).map((unit) => fill(f.unitWeighs, { unit: unit.name, n: formatNumber(unit.grams) })),
	].join(" · ");

/** The bank holds thousands: only the best matches are offered. */
export const findFoods = (foods: readonly Food[], text: string, limit?: number) => bestMatches(foods, text, (food) => food.name, limit);
