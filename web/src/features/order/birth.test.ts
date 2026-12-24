import { describe, expect, it } from "vitest";
import { isoOf, partsOf } from "./birth";

describe("birth date", () => {
	it("goes to ISO and back", () => {
		expect(isoOf({ year: 1374, month: 1, day: 23 })).toBe("1995-04-12");
		expect(partsOf("1995-04-12")).toEqual({ year: 1374, month: 1, day: 23 });
	});
	it("refuses unfinished and impossible days", () => {
		expect(isoOf({ year: 1374, month: null, day: 23 })).toBeNull();
		expect(isoOf({ year: 1374, month: 8, day: 31 })).toBeNull();
		expect(isoOf({ year: 1374, month: 12, day: 30 })).toBeNull();
		expect(isoOf({ year: 1375, month: 12, day: 30 })).toBe("1997-03-20");
	});
});
