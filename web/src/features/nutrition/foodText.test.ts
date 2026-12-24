import { describe, expect, it } from "vitest";
import { findFoods } from "./foodText";
import type { Food } from "./week";

const food = (name: string): Food => ({ id: name.length, name, units: [], kcal: 1, protein: 1, carbs: 1, fat: 1 });

describe("searching the food bank", () => {
	const bank = ["شیر موز", "موز خشک شده", "موز", "پنیر"].map(food);
	it("puts the plain food before the ones that only mention it", () => {
		expect(findFoods(bank, "موز").map((one) => one.name)).toEqual(["موز", "موز خشک شده", "شیر موز"]);
	});
	it("reads Arabic letters and half-spaces as the same word, and stops at the limit", () => {
		expect(findFoods([food("نان\u200cسبوس‌دار کوچک")], "نان سبوس دار كوچك")).toHaveLength(1);
		expect(findFoods(bank, "موز", 2)).toHaveLength(2);
	});
});
