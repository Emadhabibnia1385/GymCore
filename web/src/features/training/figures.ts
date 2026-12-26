import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { Last, Slot } from "./api";

const r = t.training;
const DIGITS = "۰۱۲۳۴۵۶۷۸۹";

/** «۸-۱۲», «12», «8 تا 10» → the first number; «تا ناتوانی» → null. */
export function firstNumber(text: string | null): number | null {
	const latin = (text ?? "").replace(/[۰-۹]/g, (digit) => String(DIGITS.indexOf(digit)));
	const found = latin.match(/\d+/);
	return found ? Number(found[0]) : null;
}

export const weightText = (weight: number | null) => (weight ? fill(r.kilos, { n: formatNumber(weight) }) : r.bodyWeight);
export const setText = (set: { weight: number | null; reps: number }) => fill(r.setText, { reps: formatNumber(set.reps), weight: weightText(set.weight) }).replaceAll(" ", "\u00a0");

/** What a set starts filled with, so most sets take one press: the coach's figure, else last time's. */
export function prefill(slot: Slot | undefined, last: Last | undefined, no: number, side: 0 | 1): { reps: number | null; weight: number | null } {
	const before = last?.sets[no - 1] ?? last?.sets.at(-1);
	return { reps: firstNumber(slot?.reps ?? null) ?? before?.reps ?? null, weight: slot?.kilos[side] ?? slot?.kilos[0] ?? before?.weight ?? null };
}

export function clock(seconds: number): string {
	const two = (value: number) => value.toString().padStart(2, "0").replace(/\d/g, (digit) => DIGITS.charAt(Number(digit)));
	return `${two(Math.floor(seconds / 60))}:${two(seconds % 60)}`;
}
