import { describe, expect, it } from "vitest";
import { ALL_GROUPS, inGroups } from "./groups";

const pushdown = { muscles: ["TRICEPS" as const], equipment: ["CABLE" as const] };
const dip = { muscles: ["CHEST" as const, "TRICEPS" as const], equipment: ["BODYWEIGHT" as const] };
const unknown = { muscles: [], equipment: [] };

describe("the groups of an exercise", () => {
	it("shows everything until one is chosen", () => {
		expect([pushdown, dip, unknown].every((row) => inGroups(row, ALL_GROUPS))).toBe(true);
	});
	it("needs both the muscle and the tool", () => {
		expect(inGroups(dip, { muscle: "TRICEPS", equipment: "all" })).toBe(true);
		expect(inGroups(dip, { muscle: "TRICEPS", equipment: "CABLE" })).toBe(false);
		expect(inGroups(pushdown, { muscle: "TRICEPS", equipment: "CABLE" })).toBe(true);
	});
	it("splits with and without a machine, and leaves out what is not known", () => {
		expect([pushdown, dip, unknown].map((row) => inGroups(row, { muscle: "all", equipment: "ANY_MACHINE" }))).toEqual([true, false, false]);
		expect([pushdown, dip, unknown].map((row) => inGroups(row, { muscle: "all", equipment: "NO_MACHINE" }))).toEqual([false, true, false]);
		expect(inGroups(unknown, { muscle: "NONE", equipment: "all" })).toBe(true);
	});
});
