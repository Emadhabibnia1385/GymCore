import { AreaChart } from "@nyxon/nasim";
import { fill, t } from "@/strings";
import { monthAxis, monthPoints, yTicks } from "./chart";

const d = t.dashboard;
export type MonthPoint = { month: number; label: string; income: number; expenses: number; is_future: boolean };

/** Income and expenses for each month of a Jalali year. */
export function YearChart({ year, months }: { year: string; months: MonthPoint[] }) {
	const peak = months.reduce((best, row) => (row.income > best.income ? row : best), months[0]);
	const ceiling = Math.max(0, ...months.flatMap((row) => [row.income, row.expenses]));
	return (
		<AreaChart
			data-testid="year-chart"
			title={fill(d.chartTitle, { year })}
			summary={fill(d.chartSummary, { year, peak: peak.label })}
			empty={d.chartEmpty}
			ticks={monthAxis(months, year)}
			series={[
				{ key: "income", label: d.chartIncome, points: monthPoints(months, "income") },
				{ key: "expenses", label: d.chartExpenses, points: monthPoints(months, "expenses") },
			]}
			yTicks={yTicks(ceiling)}
			table={{ showLabel: d.chartShowTable, label: d.chartTableLabel, stepHeader: d.chartStep }}
		/>
	);
}
