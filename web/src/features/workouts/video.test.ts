import { expect, it } from "vitest";
import { videoUrl } from "./video";

it("searches YouTube for the exercise, whatever its name holds", () => {
	expect(videoUrl(" Farmer's walk & carry ")).toBe("https://www.youtube.com/results?search_query=Farmer%27s+walk+%26+carry+exercise");
	expect(new URL(videoUrl("تردمیل")).searchParams.get("search_query")).toBe("تردمیل exercise");
});
