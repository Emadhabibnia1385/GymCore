import { expect, test } from "vitest";
import { moments } from "./media";

test("stills come from inside the video, spread evenly", () => {
	expect(moments(8, 4)).toEqual([1, 3, 5, 7]);
});
