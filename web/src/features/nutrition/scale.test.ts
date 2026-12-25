import { describe, expect, it } from "vitest";
import type { Target } from "./api";
import { offTarget, scaleWeek } from "./scale";
import { daySums, emptyWeek, freeItem, type Item } from "./week";

const MEALS = ["صبحانه", "میان‌وعده", "ناهار", "عصرانه", "شام"].map((title) => ({ title, time: null }));
const food = (name: string, amount: number, unit: string, unit_grams: number, [kcal, protein, carbs, fat]: (number | null)[]): Item => ({ name, amount, unit, unit_grams, kcal: kcal!, protein: protein!, carbs: carbs!, fat: fat! });
const aim = (calories: number, protein: number, carbs: number, fat: number): Target => ({ bmr: 0, calories, protein, carbs, fat });
const week = () => {
	const made = emptyWeek(MEALS);
	made.days[0]!.meals = [
		[food("نان", 2, "کف دست", 30, [260, 8, 52, 1.5]), food("تخم مرغ", 2, "عدد", 50, [155, 13, 1.1, 11]), food("چای", 1, "لیوان", 200, [null, null, null, null])],
		[food("بادام", 10, "گرم", 1, [579, 21, 22, 50])],
		[food("مرغ", 150, "گرم", 1, [165, 31, 0, 3.6]), food("برنج", 10, "قاشق", 15, [130, 2.7, 28, 0.3]), food("روغن زیتون", 1, "قاشق", 13, [884, 0, 0, 100]), freeItem("سبزی")],
		[food("موز", 1, "عدد", 118, [89, 1.1, 23, 0.3])],
		[food("ماست", 200, "گرم", 1, [61, 3.5, 4.7, 3.3])],
	];
	return made;
};

describe("a week for someone else's figures", () => {
	it("brings protein, carbs and fat within three grams along with the calories", () => {
		for (const target of [aim(1500, 110, 160, 47), aim(1900, 130, 220, 56), aim(2400, 180, 260, 71), aim(1700, 150, 130, 64)]) {
			const day = scaleWeek(week(), () => target).days[0]!;
			expect(offTarget(day, target)).toEqual([]);
			expect(Math.abs(daySums(day).kcal - target.calories)).toBeLessThan(target.calories * 0.03);
			for (const item of day.meals.flat()) if (item.amount !== null) expect(item.amount % (item.unit_grams === 1 ? 5 : 0.5)).toBe(0);
		}
	});
	it("says what the day's own foods cannot reach, and keeps every food on the plate", () => {
		const plain = week();
		plain.days[0]!.meals = [[food("برنج", 10, "قاشق", 15, [130, 2.7, 28, 0.3])]];
		const target = aim(1500, 120, 150, 47);
		const missed = offTarget(scaleWeek(plain, () => target).days[0]!, target);
		expect(missed.find((one) => one.macro === "protein")!.grams).toBeLessThan(-50);
		expect(scaleWeek(week(), () => aim(300, 5, 60, 4)).days[0]!.meals.flat().every((item) => item.amount === null || item.amount > 0)).toBe(true);
	});
	it("leaves words, unknown foods, empty days and the first week alone", () => {
		const first = week();
		const next = scaleWeek(first, () => aim(2400, 180, 260, 71));
		expect(next.days[0]!.meals[0]![2]).toEqual(first.days[0]!.meals[0]![2]);
		expect(next.days[0]!.meals[2]![3]).toEqual(freeItem("سبزی"));
		expect(next.days[1]).toEqual(first.days[1]);
		expect(first).toEqual(week());
	});
	it("aims each day at its own target", () => {
		const two = week();
		two.days[1] = { rest: true, meals: two.days[0]!.meals };
		const next = scaleWeek(two, (day) => (day.rest ? aim(1500, 110, 160, 47) : aim(1900, 130, 220, 56)));
		expect(daySums(next.days[0]!).kcal).toBeGreaterThan(daySums(next.days[1]!).kcal + 300);
	});
});
