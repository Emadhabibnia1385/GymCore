import { expect, it } from "vitest";
import type { Measurement } from "@/features/body/api";
import type { Goal } from "./api";
import { lastChange, pathSteps } from "./goalPath";

const goal = { metric: "weight", start: 80, start_iso: "2026-01-01", path: [{ iso: "2026-01-01", value: 80 }, { iso: "2026-02-01", value: 77 }, { iso: "2026-03-01", value: 74 }] } as Goal;
const row = (iso: string, weight: number | null) => ({ iso, weight }) as Measurement;

it("puts each measurement beside the line and leaves the due day open", () => {
	const steps = pathSteps(goal, [row("2026-01-01", 81), row("2026-02-01", 78), row("2026-02-01", null)]);
	expect(steps.map((step) => step.actual)).toEqual([80, 78, null]);
	expect(steps.map((step) => step.planned)).toEqual([80, 77, 74]);
});

it("calls one measurement a first one, not a change", () => {
	expect(lastChange([], "weight")).toBeNull();
	expect(lastChange([row("2026-01-01", 80)], "weight")).toEqual({ latest: 80, change: 0, date: null });
	const rows = [{ ...row("2026-01-01", 80.4), date: "1404/10/11" }, row("2026-02-01", null), row("2026-03-01", 79.1)];
	expect(lastChange(rows, "weight")).toEqual({ latest: 79.1, change: -1.3, date: "1404/10/11" });
});
