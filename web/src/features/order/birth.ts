import { CalendarDate, parseDate, PersianCalendar, toCalendar } from "@internationalized/date";

export type BirthParts = { year: number | null; month: number | null; day: number | null };
const persian = new PersianCalendar();

export function partsOf(iso: string | null): BirthParts {
	if (!iso) return { year: null, month: null, day: null };
	const { year, month, day } = toCalendar(parseDate(iso), persian);
	return { year, month, day };
}

/** The ISO date of a Persian one; null while it is unfinished or for a day that month lacks. */
export function isoOf({ year, month, day }: BirthParts): string | null {
	if (!year || !month || !day) return null;
	const date = new CalendarDate(persian, year, month, day); // clamps a 31st in a 30-day month
	return date.day === day ? toCalendar(date, parseDate("2000-01-01").calendar).toString() : null;
}

export const thisYear = () => partsOf(new Date().toISOString().slice(0, 10)).year ?? 1400;
