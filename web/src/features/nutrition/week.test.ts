import { describe, expect, it } from "vitest";
import { addMeal, cleaned, copyDay, daySums, emptyWeek, type Food, freeItem, fromFood, inUnit, isEmpty, removeMeal, todayIndex } from "./week";

const MEALS = ["صبحانه", "میان‌وعده", "ناهار", "عصرانه", "شام"].map((title) => ({ title, time: null }));
const egg: Food = { id: 1, name: "تخم‌مرغ", units: [{ name: "عدد", grams: 50 }, { name: "لیوان", grams: 200 }], kcal: 155, protein: 13, carbs: 1.1, fat: 11 };

describe("the week of meals", () => {
	it("adds up a day from grams, and free words add nothing", () => {
		const day = { rest: false, meals: [[{ ...fromFood(egg), amount: 3 }], [freeItem("وعدهٔ آزاد")]] };
		expect(daySums(day).kcal).toBeCloseTo(232.5);
		expect(daySums(day).protein).toBeCloseTo(19.5);
	});
	it("keeps the weight when the unit changes, both ways", () => {
		const grams = inUnit({ ...fromFood(egg), amount: 3 }, "گرم", egg);
		expect([grams.amount, grams.unit_grams]).toEqual([150, 1]);
		expect(inUnit(grams, "عدد", egg).amount).toBe(3);
		expect(inUnit(grams, "لیوان", egg).amount).toBe(0.75);
		expect(fromFood({ ...egg, units: [] })).toMatchObject({ amount: 100, unit: "گرم", unit_grams: 1 });
	});
	it("copies the meals but not the kind of day, and shares nothing", () => {
		const week = emptyWeek(MEALS);
		week.days[0]!.meals[0] = [fromFood(egg)];
		week.days[1]!.rest = true;
		const copied = copyDay(week, 0, [1]);
		expect(copied.days[1]!.rest).toBe(true);
		expect(copied.days[1]!.meals[0]![0]).toEqual(week.days[0]!.meals[0]![0]);
		expect(copied.days[1]!.meals[0]![0]).not.toBe(week.days[0]!.meals[0]![0]);
		expect(copied.days[2]!.meals.flat()).toEqual([]);
	});
	it("adds and removes a meal on every day", () => {
		const more = addMeal(emptyWeek(MEALS), "قبل خواب");
		expect(more.days.every((day) => day.meals.length === more.meals.length)).toBe(true);
		const less = removeMeal(more, 0);
		expect(less.days.every((day) => day.meals.length === less.meals.length)).toBe(true);
	});
	it("drops lines without words", () => {
		const week = emptyWeek(MEALS);
		week.days[0]!.meals[0] = [freeItem("  ")];
		expect(isEmpty(cleaned(week))).toBe(true);
	});
	it("starts the week on Saturday", () => {
		expect(todayIndex(new Date(2026, 11, 26))).toBe(0);
		expect(todayIndex(new Date(2026, 11, 25))).toBe(6);
	});
});
