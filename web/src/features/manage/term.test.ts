import { describe, expect, it } from "vitest";
import { monthsBetween, termEnd } from "./term";

describe("a remote term", () => {
	it("ends a whole number of thirty-day months later, across a new year and a clock change", () => {
		expect(termEnd("2026-12-24", 1)).toBe("2027-01-23");
		expect(termEnd("2026-03-01", 3)).toBe("2026-05-30");
	});
	it("knows a usual length from one picked by hand", () => {
		expect(monthsBetween("2026-12-24", termEnd("2026-12-24", 12))).toBe(12);
		expect(monthsBetween("2026-12-24", "2027-01-10")).toBeNull();
	});
});
