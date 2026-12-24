import type { BodyProfile, Measurement } from "@/features/body";
import type { Day, NutritionBody, NutritionPlan } from "./api";

export type DayDraft = { [K in keyof Day]: number | undefined };
export type Draft = {
	gender: NutritionBody["gender"] | null;
	age: number | undefined;
	height: number | undefined;
	weight: number | undefined;
	bodyFat: number | undefined;
	training: DayDraft;
	hasRest: boolean;
	rest: DayDraft;
	note: string;
};

// The figures the coach's own spreadsheet starts from.
const TRAINING: Day = { activity: 1.5, change: 0, protein: 2, fat: 25 };
const REST: Day = { activity: 1.2, change: 0, protein: 1.7, fat: 20 };

/** What is already known about the student, then what the last plan said, then blank. */
export function startDraft(profile: BodyProfile, measurements: readonly Measurement[], last: NutritionPlan | undefined): Draft {
	const weight = measurements.findLast((row) => row.weight !== null)?.weight;
	return {
		gender: profile.gender ?? last?.gender ?? null,
		age: profile.age ?? last?.age,
		height: profile.height_cm ?? last?.height_cm,
		weight: weight ?? last?.weight,
		bodyFat: last?.body_fat ?? undefined,
		training: last?.training ?? TRAINING,
		hasRest: Boolean(last?.rest),
		rest: last?.rest ?? REST,
		note: "",
	};
}

const whole = (day: DayDraft): Day | null => (Object.values(day).every((value) => value !== undefined) ? (day as Day) : null);

/** The request, or null while something is still missing. */
export function toBody(draft: Draft): NutritionBody | null {
	const { gender, age, height, weight } = draft;
	const training = whole(draft.training);
	const rest = draft.hasRest ? whole(draft.rest) : null;
	if (!gender || !age || !height || !weight || !training || (draft.hasRest && !rest)) return null;
	return { gender, age, height_cm: height, weight, body_fat: draft.bodyFat ?? null, training, rest, note: draft.note.trim() || null };
}
