import { describe, expect, it } from "vitest";
import type { Workout } from "./api";
import { copyItem, moveItem, newItem, toBody, toDraft } from "./draft";

const exercise = { id: 7, name: "Bench Press", image: 0, active: true, used: 0, moving: false, own_start: 0, own_peak: 0, muscles: [], equipment: [] };
const main = newItem("MAIN", exercise, []);
const warm = newItem("WARMUP", exercise, []);

describe("the builder's draft", () => {
	it("starts a new exercise from the last one's figures", () => {
		const edited = { ...main, sets: [{ ...main.sets[0]!, reps: "8" }] };
		expect(newItem("MAIN", exercise, [edited]).sets[0]!.reps).toBe("8");
		expect(warm.sets).toEqual([]);
	});

	it("moves only inside a section and stops at its ends", () => {
		const second = copyItem(main);
		const items = [main, warm, second];
		expect(moveItem(items, second.key, -1).map((i) => i.key)).toEqual([second.key, warm.key, main.key]);
		expect(moveItem(items, main.key, -1)).toEqual(items);
		expect(moveItem(items, warm.key, 1)).toEqual(items);
	});

	it("keeps a saved line's id and sends ids, not whole exercises", () => {
		const { key: _key, ...item } = main;
		const workout = { title: " A ", iso: "2026-01-01", rest_between: null, note: null, item_list: [{ ...item, id: 5 }] } as unknown as Workout;
		const body = toBody(toDraft(workout));
		expect(body.title).toBe("A");
		expect(body.items[0]).toMatchObject({ id: 5, exercise_id: 7, pair_id: null });
		expect(body.items[0]).not.toHaveProperty("exercise");
		expect(copyItem(toDraft(workout).items[0]!).id).toBeNull();
	});
});
