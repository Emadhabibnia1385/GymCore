import { describe, expect, it } from "vitest";
import { shownSets, withOp, type Op } from "./queue";

const op = (no: number, reps: number | null): Op => ({ item: 1, exercise: 2, no, value: reps === null ? null : { reps, weight: 60 } });
const saved = { id: 9, item_id: 1, exercise_id: 2, name: "x", set_no: 1, weight: 50, reps: 5, is_record: true };

describe("sets waiting for the network", () => {
	it("keeps only the newest word about a set", () => {
		expect(withOp([op(1, 5), op(2, 5)], op(1, 8))).toEqual([op(2, 5), op(1, 8)]);
	});
	it("shows what is waiting over what is saved", () => {
		expect(shownSets([saved], [op(1, 8)])).toEqual([{ item: 1, exercise: 2, no: 1, reps: 8, weight: 60, record: false, sent: false }]);
	});
	it("hides a set that is being taken back", () => {
		expect(shownSets([saved], [op(1, null)])).toEqual([]);
	});
});
