import { t } from "@/strings";
import type { Macro } from "./macros";

/** One line of a meal. Figures are per 100 grams, copied from the food bank; words alone carry only a name. */
export type Item = { name: string; amount: number | null; unit: string | null; unit_grams: number | null; kcal: number | null } & Record<Macro, number | null>;
export type Unit = { name: string; grams: number };
/** Units: the measures it is written in, the usual one first; grams always work and are not listed. */
export type Food = Omit<Item, "amount" | "unit" | "unit_grams"> & { id: number; units: Unit[] };
export type Meal = { title: string; time: string | null };
export type DayMeals = { rest: boolean; meals: Item[][] };
/** Seven days, شنبه first; every day has one list per meal. The same shape as app/services/meals.py. */
export type Week = { meals: Meal[]; days: DayMeals[] };
export type Sums = { kcal: number } & Record<Macro, number>;

const FIGURES = ["kcal", "protein", "carbs", "fat"] as const;
export const MAX_MEALS = 7;
export const GRAM = t.nutrition.units.protein;

/** A blank week with the coach's usual meals. */
export const emptyWeek = (meals: readonly Meal[]): Week => ({
	meals: meals.map((meal) => ({ ...meal })),
	days: t.nutrition.week.days.map(() => ({ rest: false, meals: meals.map(() => []) })),
});

export function itemSums(item: Item): Sums {
	const share = ((item.amount ?? 0) * (item.unit_grams ?? 0)) / 100;
	return { kcal: (item.kcal ?? 0) * share, protein: (item.protein ?? 0) * share, carbs: (item.carbs ?? 0) * share, fat: (item.fat ?? 0) * share };
}

export function daySums(day: DayMeals): Sums {
	const total: Sums = { kcal: 0, protein: 0, carbs: 0, fat: 0 };
	for (const item of day.meals.flat()) {
		const sums = itemSums(item);
		for (const key of FIGURES) total[key] += sums[key];
	}
	return total;
}

/** A food starts at one of its usual unit, or at 100 grams when it is only weighed. */
export const fromFood = ({ id: _id, units: [unit], ...food }: Food): Item => ({ ...food, amount: unit ? 1 : 100, unit: unit?.name ?? GRAM, unit_grams: unit?.grams ?? 1 });
export const freeItem = (name = ""): Item => ({ name, amount: null, unit: null, unit_grams: null, kcal: null, protein: null, carbs: null, fat: null });

const round = (value: number) => Math.round(value * 100) / 100;

/** The same amount of food said in another unit. */
export function inUnit(item: Item, unit: string, food: Food | undefined): Item {
	if (unit === item.unit) return item;
	const unit_grams = unit === GRAM ? 1 : (food?.units.find((one) => one.name === unit)?.grams ?? item.unit_grams ?? 1);
	return { ...item, unit, unit_grams, amount: item.amount === null ? null : round((item.amount * (item.unit_grams ?? 1)) / unit_grams) };
}

export const changeDay = (week: Week, index: number, patch: Partial<DayMeals>): Week => ({ ...week, days: week.days.map((day, n) => (n === index ? { ...day, ...patch } : day)) });
/** The meals of one day on others too; what kind of day each one is stays. */
export const copyDay = (week: Week, from: number, to: readonly number[]): Week => ({ ...week, days: week.days.map((day, n) => (to.includes(n) ? { ...day, meals: week.days[from]!.meals.map((meal) => meal.map((item) => ({ ...item }))) } : day)) });
export const addMeal = (week: Week, title: string): Week => ({ meals: [...week.meals, { title, time: null }], days: week.days.map((day) => ({ ...day, meals: [...day.meals, []] })) });
export const removeMeal = (week: Week, index: number): Week => ({ meals: week.meals.filter((_, n) => n !== index), days: week.days.map((day) => ({ ...day, meals: day.meals.filter((_, n) => n !== index) })) });

/** Ready to store: lines with no words are dropped. */
export const cleaned = (week: Week): Week => ({
	meals: week.meals.map((meal) => ({ title: meal.title.trim(), time: meal.time?.trim() || null })),
	days: week.days.map((day) => ({ ...day, meals: day.meals.map((meal) => meal.filter((item) => item.name.trim()).map((item) => ({ ...item, name: item.name.trim() }))) })),
});
export const isEmpty = (week: Week) => week.days.every((day) => day.meals.every((meal) => meal.length === 0));

/** شنبه = 0. */
export const todayIndex = (now = new Date()) => (now.getDay() + 1) % 7;
