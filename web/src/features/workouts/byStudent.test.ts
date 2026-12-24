import { expect, it } from "vitest";
import { byStudent } from "./byStudent";

const row = (id: number, person_id: number, iso: string, sent = true) => ({ id, person_id, person_name: "سارا", title: "x", date: iso, iso, sent, items: 3 });

it("shows each student once, with their newest day, and keeps namesakes apart", () => {
	const rows = byStudent([row(1, 5, "2026-01-02"), row(2, 5, "2026-03-01", false), row(3, 5, "2026-02-01"), row(4, 6, "2026-01-01")]);
	expect(rows.map((r) => [r.id, r.programs, r.drafts, r.iso, r.status])).toEqual([["5", 3, 1, "2026-03-01", "draft"], ["6", 1, 0, "2026-01-01", "sent"]]);
});
