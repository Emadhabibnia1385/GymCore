import { describe, expect, it } from "vitest";
import { bestMatches } from "./search";

describe("bestMatches", () => {
	const bank = Array.from({ length: 4000 }, (_, n) => ({ name: `پرس شماره ${n}` })).concat({ name: "پرس" }, { name: "نشر جانب" });
	const names = (text: string) => bestMatches(bank, text, (row) => row.name).map((row) => row.name);

	it("never hands a picker the whole bank", () => expect(names("پ")).toHaveLength(30));
	it("puts the nearest name first", () => expect(names("پرس")[0]).toBe("پرس"));
	it("reads past Arabic letters, spaces and half-spaces", () => expect(names("نشرجانب")).toEqual(["نشر جانب"]));
});
