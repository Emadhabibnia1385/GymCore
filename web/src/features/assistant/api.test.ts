import { expect, test } from "vitest";
import { readLines, type Said } from "./api";

test("a line that arrives in pieces, cut inside a letter, is read whole", async () => {
	const bytes = new TextEncoder().encode('{"type":"chat","id":3}\n{"type":"text","text":"سلام"}\n{"type":"done"}\n');
	const body = new ReadableStream<Uint8Array>({
		start(controller) {
			for (let at = 0; at < bytes.length; at += 5) controller.enqueue(bytes.slice(at, at + 5));
			controller.close();
		},
	});
	const said: Said[] = [];
	for await (const one of readLines(body)) said.push(one);
	expect(said).toEqual([{ type: "chat", id: 3 }, { type: "text", text: "سلام" }, { type: "done" }]);
});
