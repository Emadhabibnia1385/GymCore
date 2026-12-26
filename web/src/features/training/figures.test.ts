import { describe, expect, it } from "vitest";
import { clock, firstNumber, prefill } from "./figures";

describe("a set's first figures", () => {
	const slot = { no: 1, reps: "۸-۱۲", weight: null, kilos: [60, 20], rest: 90 };
	const last = { date: "", sets: [{ weight: 55, reps: 9 }, { weight: 57.5, reps: 7 }] };
	it("reads the coach's words", () => {
		expect([firstNumber("۸-۱۲"), firstNumber("10"), firstNumber("تا ناتوانی"), firstNumber(null)]).toEqual([8, 10, null, null]);
	});
	it("takes the program first, and each side of a superset its own", () => {
		expect(prefill(slot, last, 1, 0)).toEqual({ reps: 8, weight: 60 });
		expect(prefill(slot, last, 1, 1)).toEqual({ reps: 8, weight: 20 });
	});
	it("falls back to last time, the same set or its last one", () => {
		expect(prefill({ ...slot, reps: null, kilos: [null] }, last, 2, 0)).toEqual({ reps: 7, weight: 57.5 });
		expect(prefill(undefined, last, 5, 0)).toEqual({ reps: 7, weight: 57.5 });
		expect(prefill(undefined, undefined, 1, 0)).toEqual({ reps: null, weight: null });
	});
	it("writes a clock", () => expect(clock(95)).toBe("۰۱:۳۵"));
});
