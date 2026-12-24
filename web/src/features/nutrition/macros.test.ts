import { describe, expect, it } from "vitest";
import { slices } from "./macros";

describe("the macro ring", () => {
	it("closes the circle with each macro's share of the energy", () => {
		const [protein, carbs, fat] = slices({ bmr: 1690, calories: 2915, protein: 126, carbs: 420, fat: 81 });
		expect([protein!.percent, carbs!.percent, fat!.percent]).toEqual([17, 58, 25]);
		expect(fat!.from + fat!.size).toBeCloseTo(100);
		expect(carbs!.from).toBeCloseTo(protein!.size);
	});
	it("does not divide by nothing", () => {
		expect(slices({ bmr: 0, calories: 0, protein: 0, carbs: 0, fat: 0 }).every((one) => one.size === 0)).toBe(true);
	});
});
