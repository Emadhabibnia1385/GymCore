export const MONTHS = [1, 2, 3, 6, 12] as const;
const DAY = 86_400_000;

/** A coach's month is thirty days; a year is a year. */
const daysOf = (months: number) => (months === 12 ? 365 : months * 30);

export const termEnd = (start: string, months: number) => new Date(Date.parse(start) + daysOf(months) * DAY).toISOString().slice(0, 10);

/** Which of the usual lengths this is, or null for one picked by hand. */
export function monthsBetween(start: string, end: string): number | null {
	const days = Math.round((Date.parse(end) - Date.parse(start)) / DAY);
	return MONTHS.find((months) => daysOf(months) === days) ?? null;
}
