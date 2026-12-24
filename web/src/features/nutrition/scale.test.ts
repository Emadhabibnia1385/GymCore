import { describe, expect, it } from "vitest";
import { scaleWeek } from "./scale";
import { daySums, emptyWeek, freeItem, type Item } from "./week";

const MEALS = ["صبحانه", "میان‌وعده", "ناهار", "عصرانه", "شام"].map((title) => ({ title, time: null }));
const food = (name: string, amount: number, unit: string, unit_grams: number, kcal: number | null): Item => ({ name, amount, unit, unit_grams, kcal, protein: 1, carbs: 1, fat: 1 });
const week = () => {
	const made = emptyWeek(MEALS);
	made.days[0]!.meals[0] = [food("نان", 2, "کف دست", 30, 260), food("مرغ", 150, "گرم", 1, 165), food("برنج", 8, "قاشق", 15, 130), food("چای", 1, "لیوان", 200, null), freeItem("سبزی")];
	return made;
};

describe("a week for someone else's calories", () => {
	it("lands near the target, up and down, in amounts a kitchen can measure", () => {
		for (const target of [350, 560, 800, 1100]) {
			const day = scaleWeek(week(), () => target).days[0]!;
			expect(Math.abs(daySums(day).kcal - target)).toBeLessThan(target * 0.03);
			const [bread, chicken, rice] = day.meals[0]!;
			expect([bread!.amount! % 0.5, chicken!.amount! % 5, rice!.amount! % 0.5]).toEqual([0, 0, 0]);
		}
	});
	it("gives more bread for more calories, and never none", () => {
		expect(scaleWeek(week(), () => 850).days[0]!.meals[0]![0]!.amount).toBeGreaterThanOrEqual(2.5);
		expect(scaleWeek(week(), () => 50).days[0]!.meals[0]!.every((item) => item.amount === null || item.amount > 0)).toBe(true);
	});
	it("leaves words, unknown foods, empty days and the first week alone", () => {
		const first = week();
		const next = scaleWeek(first, () => 900);
		expect(next.days[0]!.meals[0]!.slice(3)).toEqual(first.days[0]!.meals[0]!.slice(3));
		expect(next.days[1]).toEqual(first.days[1]);
		expect(first).toEqual(week());
	});
	it("aims each day at its own target", () => {
		const two = week();
		two.days[1] = { rest: true, meals: two.days[0]!.meals };
		const next = scaleWeek(two, (day) => (day.rest ? 500 : 900));
		expect(daySums(next.days[0]!).kcal).toBeGreaterThan(daySums(next.days[1]!).kcal);
	});
});
