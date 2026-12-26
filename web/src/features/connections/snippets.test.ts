import { describe, expect, it } from "vitest";
import { snippet, TOOLS } from "./snippets";

const url = "https://panel.example";

describe("what is pasted to connect a tool", () => {
	it("carries the address and the key everywhere, with nothing left to fill in", () => {
		for (const tool of TOOLS) {
			const text = snippet(tool, url, "gck_abc");
			expect(text).toContain("Bearer gck_abc");
			expect(text).toContain(url);
			expect(text).not.toMatch(/\{(url|key)\}/);
		}
	});
	it("is valid JSON where JSON is asked for", () => {
		expect(JSON.parse(snippet("other", url, "k")).mcpServers.gymcore.url).toBe(`${url}/api/mcp`);
	});
});
