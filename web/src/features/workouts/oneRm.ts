// The kilos a percentage means, as the builder shows them while the coach types. The program
// itself is worked out by the server (app/services/records.py); the two follow the same rules.
const STEP = 0.5;
const latin = (text: string) => text.trim().replace(/[۰-۹]/g, (d) => String(d.charCodeAt(0) - 0x06f0)).replace(/٫/g, ".").replace(/٪/g, "%");

/** One repetition is already the maximum; more follow the coach's formula. */
export const oneRm = (weight: number, reps: number) => (reps === 1 ? weight : weight * (1 + reps / 30));

/** «80%», «۸۰٪» or «80»; null for anything that is not one percentage, like «RPE 8». */
export function percent(text: string | null): number | null {
	const match = /^(\d{1,3}(?:\.\d+)?)\s*(%?)$/.exec(latin(text ?? ""));
	if (!match) return null;
	const value = Number(match[1]);
	return value >= (match[2] ? 1 : 30) && value <= 120 ? value : null;
}

const kilos = (text: string) => {
	const match = /^(\d{1,4}(?:\.\d+)?)\s*(?:kg|کیلو|کیلوگرم)?$/i.exec(latin(text));
	return match ? Number(match[1]) : null;
};

const round = (value: number) => String(Math.round(value * 10) / 10);

/** The 1RM of each movement of a line: what the coach typed for the first one wins. */
export function maxesOf(item: { exercise: { id: number } | null; pair: { id: number } | null; one_rm: string | null }, records: ReadonlyMap<number, number>): (number | null)[] {
	const known = (id: number | undefined) => (id === undefined ? null : (records.get(id) ?? null));
	const first = item.one_rm?.trim() ? kilos(item.one_rm) : known(item.exercise?.id);
	return item.pair ? [first, known(item.pair.id)] : [first];
}

/** «96 kg», or «96 + 40 kg» for a superset; null when there is nothing to work it out from. */
export function weightFor(intensity: string | null, maxes: readonly (number | null)[]): string | null {
	const share = percent(intensity);
	if (share === null || !maxes.some(Boolean)) return null;
	return `${maxes.map((max) => (max ? round(Math.round((max * share) / 100 / STEP) * STEP) : "—")).join(" + ")} kg`;
}
