import { expect, it } from "vitest";
import { mergeMessages } from "./merge";

it("joins pages without repeats and takes the newest state", () => {
	expect(mergeMessages([{ id: 1, v: "a" }, { id: 2, v: "old" }], [{ id: 3, v: "c" }, { id: 2, v: "new" }])).toEqual([{ id: 1, v: "a" }, { id: 2, v: "new" }, { id: 3, v: "c" }]);
});
