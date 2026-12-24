import { describe, expect, it } from "vitest";
import { startDraft, toBody } from "./form";

const rules = { training: { activity: 1.5, change: 0, protein: 2, fat: 25 }, rest: { activity: 1.2, change: 0, protein: 2, fat: 25 } };
const profile = { gender: null, birth_date: null, height_cm: null, job: null, goal: null, injuries: null, description: null, age: null };

describe("the nutrition form", () => {
	it("is not ready until the body is known", () => {
		expect(toBody(startDraft(profile, [], undefined, rules))).toBeNull();
	});
	it("starts from the profile and asks for a whole rest day only when there is one", () => {
		const draft = { ...startDraft({ ...profile, gender: "MALE", age: 30, height_cm: 172 }, [], undefined, rules), weight: 76 };
		expect(toBody(draft)).toMatchObject({ gender: "MALE", weight: 76, body_fat: null, rest: null });
		expect(toBody({ ...draft, hasRest: true, rest: { ...draft.rest, fat: undefined } })).toBeNull();
	});
});
