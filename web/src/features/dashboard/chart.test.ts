import { describe, expect, it } from "vitest";
import { fill } from "@/strings";
import { monthAxis, monthPoints, yTicks } from "./chart";

describe("yTicks", () => {
	it("draws three even steps from zero just above the largest value", () => {
		const ticks = yTicks(4_200_000);
		expect(ticks.map((tick) => tick.value)).toEqual([0, 2_000_000, 4_000_000, 6_000_000]);
	});

	it("still draws a baseline when there is no money yet", () => {
		expect(yTicks(0)[0].value).toBe(0);
		expect(yTicks(0).length).toBe(4);
	});
});

describe("a year of months", () => {
	const months = Array.from({ length: 12 }, (_, i) => ({ month: i + 1, label: `m${i + 1}`, income: 0, expenses: 0, is_future: i > 9 }));

	it("leaves a month still to come empty, and draws one without income as zero", () => {
		const points = monthPoints(months, "income");
		expect(points[9]?.value).toBe(0);
		expect(points[10]?.value).toBeNull();
	});

	it("names a few months on the axis, and every one in its title", () => {
		const axis = monthAxis(months, 1405);
		expect(axis.filter((tick) => tick.label).map((tick) => tick.label)).toEqual(["m2", "m5", "m8", "m11"]);
		expect(axis[0]?.title).toBe("m1 1405");
	});
});

describe("fill", () => {
	it("puts values into the named slots", () => {
		expect(fill("سلام {name}", { name: "سارا" })).toBe("سلام سارا");
	});
});
