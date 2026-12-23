import { expect, it } from "vitest";
import { axis } from "./axis";

it("starts under the smallest value and reaches the largest", () => {
	expect(axis(65.2, 71.5)).toEqual([64, 66, 68, 70, 72]);
	expect(axis(30, 30)).toEqual([29, 30]);
});
