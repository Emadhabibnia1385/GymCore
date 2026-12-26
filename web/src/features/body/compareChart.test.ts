import { describe, expect, it } from "vitest";
import type { Measurement } from "./api";
import { gridlines, measuresOf } from "./compareChart";

const row = (sizes: Partial<Measurement>): Measurement => ({ id: 1, date: "", iso: "", photos: [], weight: null, chest: null, waist: null, abdomen: null, hip: null, thigh: null, calf: null, biceps: null, wrist: null, neck: null, shoulder: null, forearm: null, body_fat: null, by_student: false, ...sizes });

describe("the comparison chart", () => {
	it("draws only what was measured, weight last", () => {
		expect(measuresOf([row({ weight: 80, waist: 90 }), row({ chest: 100 })])).toEqual(["chest", "waist", "weight"]);
	});
	it("has round gridlines from zero past the tallest bar", () => {
		expect(gridlines(112)).toEqual([0, 20, 40, 60, 80, 100, 120]);
		expect(gridlines(30).at(-1)).toBe(30);
	});
});
