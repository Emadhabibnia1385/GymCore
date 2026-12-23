import type { Exercise, Section, SetLine, Workout, WorkoutItem } from "./api";

/** One line of the program while it is being edited; `key` is stable across moves. */
export type DraftItem = Omit<WorkoutItem, "id"> & { key: string; id: number | null };
export type Draft = { title: string; date: string; rest: string; note: string; items: DraftItem[] };

let next = 0;
const newKey = () => `new-${++next}`;

// What the coach writes most; a new exercise starts here instead of blank.
const FIRST_SET: SetLine = { sets: "3", reps: "12", intensity: "70%", weight: null, tempo: "2020", rest: "1 min" };

export const toDraft = (workout: Workout): Draft => ({
	title: workout.title,
	date: workout.iso,
	rest: workout.rest_between ?? "",
	note: workout.note ?? "",
	items: workout.item_list.map((item) => ({ ...item, key: `item-${item.id}` })),
});

export function newItem(section: Section, exercise: Exercise | null, items: readonly DraftItem[]): DraftItem {
	const timed = section === "WARMUP" || section === "CARDIO";
	const last = items.filter((item) => item.section === section && item.sets.length > 0).at(-1)?.sets[0];
	return {
		key: newKey(), id: null, section, exercise, pair: null, name: null, pair_amount: null, speed: null, one_rm: null, note: null,
		amount: timed ? (section === "WARMUP" ? "3" : "15") : null,
		sets: timed ? [] : [{ ...(last ?? FIRST_SET) }],
	};
}

export const copyItem = (item: DraftItem): DraftItem => ({ ...item, key: newKey(), id: null, sets: item.sets.map((line) => ({ ...line })) });

/** Move an item one place inside its own section; the other sections keep their order. */
export function moveItem(items: readonly DraftItem[], key: string, step: -1 | 1): DraftItem[] {
	const item = items.find((one) => one.key === key);
	if (!item) return [...items];
	const mates = items.filter((one) => one.section === item.section);
	const other = mates[mates.indexOf(item) + step];
	if (!other) return [...items];
	return items.map((one) => (one === item ? other : one === other ? item : one));
}

export const toBody = (draft: Draft) => ({
	title: draft.title.trim(),
	program_date: draft.date,
	rest_between: draft.rest.trim() || null,
	note: draft.note.trim() || null,
	items: draft.items.map(({ key: _key, exercise, pair, ...item }) => ({ ...item, exercise_id: exercise?.id ?? null, pair_id: pair?.id ?? null })),
});

export const itemName = (item: Pick<WorkoutItem, "exercise" | "pair" | "name">) =>
	[item.exercise?.name ?? item.name, item.pair?.name].filter(Boolean).join(" + ");
