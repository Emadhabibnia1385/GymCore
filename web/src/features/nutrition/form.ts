import type { BodyProfile, Measurement } from "@/features/body";
import type { Day, NutritionBody, NutritionPlan, Rules } from "./api";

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

/** What is already known about the student, then what the last plan said, then the coach's starting figures. */
export function startDraft(profile: BodyProfile, measurements: readonly Measurement[], last: NutritionPlan | undefined, rules: Pick<Rules, "training" | "rest">): Draft {
	const weight = measurements.findLast((row) => row.weight !== null)?.weight;
	return {
		gender: profile.gender ?? last?.gender ?? null,
		age: profile.age ?? last?.age,
		height: profile.height_cm ?? last?.height_cm,
		weight: weight ?? last?.weight,
		bodyFat: last?.body_fat ?? undefined,
		training: last?.training ?? rules.training,
		hasRest: Boolean(last?.rest),
		rest: last?.rest ?? rules.rest,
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
