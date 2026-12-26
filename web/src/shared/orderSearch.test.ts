import { expect, test } from "vitest";
import { orderSearch } from "./orderSearch";

test("a sales link keeps its product and code, and nothing else", () => {
	expect(orderSearch({ product: "3", code: "NOWRUZ-20", next: "https://evil.example" })).toEqual({ product: 3, code: "NOWRUZ-20" });
	expect(orderSearch({ code: 1405 })).toEqual({ code: "1405" });
	expect(orderSearch({ product: "x", code: "<b>" })).toEqual({});
	expect(orderSearch({})).toEqual({});
});
