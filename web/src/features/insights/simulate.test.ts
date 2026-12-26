import { describe, expect, it } from "vitest";
import { simulate } from "./simulate";

const base = { income: 10_000_000, expenses: 4_000_000 };

describe("a change of price", () => {
	it("changes nothing when nothing changes", () => {
		expect(simulate(base, 0, 0)).toEqual({ income: 10_000_000, net: 6_000_000, even: 0 });
	});
	it("weighs a higher price against those who leave", () => {
		expect(simulate(base, 25, 10)).toEqual({ income: 11_250_000, net: 7_250_000, even: 20 });
		expect(simulate(base, 25, 20).income).toBe(base.income);
	});
	it("keeps to what can happen", () => {
		expect(simulate(base, 0, 150).income).toBe(0);
		expect(simulate(base, -20, 0)).toEqual({ income: 8_000_000, net: 4_000_000, even: 0 });
	});
});
