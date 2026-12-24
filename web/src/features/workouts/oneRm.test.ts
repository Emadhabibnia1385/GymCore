import { describe, expect, it } from "vitest";
import { maxesOf, oneRm, percent, weightFor } from "./oneRm";

describe("one-rep maximum", () => {
	it("follows the coach's formula", () => {
		expect(oneRm(90, 10)).toBeCloseTo(120);
		expect(oneRm(100, 1)).toBe(100);
	});
	it("reads one percentage and nothing else", () => {
		expect(["80%", "۸۰٪", "80", "8", "RPE 8", "70-80%", null].map(percent)).toEqual([80, 80, 80, null, null, null, null]);
	});
	it("turns a percentage into kilos", () => {
		expect(weightFor("80%", [120])).toBe("96 kg");
		expect(weightFor("50%", [101])).toBe("50.5 kg");
		expect(weightFor("50%", [80, null])).toBe("40 + — kg");
		expect(weightFor("RPE 8", [120])).toBeNull();
		expect(weightFor("80%", [null])).toBeNull();
	});
	it("lets a typed 1RM win over the record", () => {
		const item = { exercise: { id: 1 }, pair: { id: 2 }, one_rm: null };
		const records = new Map([[1, 100], [2, 40]]);
		expect(maxesOf(item, records)).toEqual([100, 40]);
		expect(maxesOf({ ...item, one_rm: "۹۰ کیلو" }, records)).toEqual([90, 40]);
	});
});
