import { formatNumber, formatToman } from "@/shared/format";

const compact = new Intl.NumberFormat("fa-IR", { notation: "compact", maximumFractionDigits: 1 });

type Month = { month: number; label: string; income: number; expenses: number; is_future: boolean };

/** A year's months on the axis: every third one is named, as twelve names run into each other on a
 * phone (the tooltip and the table name them all), and one still to come is a gap, not a zero. */
export function monthAxis(months: Month[], year: number | string) {
	return months.map((row, index) => ({ key: String(row.month), label: index % 3 === 1 ? row.label : "", title: `${row.label} ${year}` }));
}

export function monthPoints(months: Month[], key: "income" | "expenses") {
	return months.map((row) => (row.is_future ? { value: null, text: "—" } : { value: row[key], text: formatToman(row[key]) }));
}

/** Three even gridlines from zero to just above the largest value, rounded to 1/2/5 × 10ⁿ. */
export function yTicks(max: number): { value: number; label: string }[] {
	const rough = Math.max(max, 1) / 3;
	const magnitude = 10 ** Math.floor(Math.log10(rough));
	const step = [1, 2, 5, 10].map((m) => m * magnitude).find((s) => s >= rough) ?? rough;
	return [0, 1, 2, 3].map((i) => ({ value: i * step, label: i === 0 ? formatNumber(0) : compact.format(i * step) }));
}
