import { AreaChart, ColumnChart, SectionCard } from "@nyxon/nasim";
import { useState } from "react";
import { axis } from "@/features/body/axis";
import { formatNumber } from "@/shared/format";
import { ScrollChips } from "@/shared/ScrollChips";
import { fill, t } from "@/strings";
import { type CheckIn, type Lift, type ProgressPage, type Score, SCORES } from "./api";

const p = t.progress;
const tickLabels = (dates: string[]) => dates.map((date, index) => (index % Math.ceil(dates.length / 5) === 0 ? date.slice(2) : ""));

const scoredOf = (data: ProgressPage) => data.check_ins.filter((row) => SCORES.some((score) => row[score] !== null));
/** Whether there is any chart to draw. */
export const hasHabits = (data: ProgressPage) => data.months.some((month) => month.days > 0) || data.lifts.length > 0 || scoredOf(data).length > 1;

/** Training days, strength and how the month felt; a chart with nothing to draw is left out. */
export function HabitCharts({ data }: { data: ProgressPage }) {
	const thisMonth = data.months.at(-1);
	const scored = scoredOf(data);
	return (
		<div className="grid grid-cols-1 items-start gap-4 *:only:col-span-full xl:grid-cols-2">
			{data.months.some((month) => month.days > 0) ? (
				<SectionCard title={p.months.title}>
					<ColumnChart
						title={p.months.title}
						summary={fill(p.months.summary, { n: formatNumber(thisMonth?.days ?? 0) })}
						empty={p.months.empty}
						points={data.months.map((month) => ({ key: month.label, label: month.label, value: month.days, tooltip: fill(p.months.value, { label: month.label, n: formatNumber(month.days) }) }))}
						table={{ showLabel: t.body.showTable, label: p.months.title, columns: [p.months.day, p.months.count], rows: data.months.map((month) => ({ key: month.label, cells: [month.label, formatNumber(month.days)] })) }}
					/>
				</SectionCard>
			) : null}
			{data.lifts.length > 0 ? <Strength lifts={data.lifts} /> : null}
			{scored.length > 1 ? <Feeling rows={scored} /> : null}
		</div>
	);
}

function Feeling({ rows }: { rows: CheckIn[] }) {
	const [score, setScore] = useState<Score>("training");
	const known = rows.filter((row) => row[score] !== null);
	const last = known.at(-1)?.[score];
	return (
		<SectionCard title={p.habits.title} description={p.habits.hint}>
			<div className="flex flex-col gap-4">
				<ScrollChips inset="card" label={p.habits.pick} value={score} onChange={(value) => setScore(value as Score)} options={SCORES.map((one) => ({ value: one, label: p.scores[one] }))} />
				{known.length < 2 ? <p className="text-sm text-muted">{p.habits.empty}</p> : (
					<AreaChart
						title={p.scores[score]}
						summary={fill(p.habits.summary, { field: p.scores[score], n: formatNumber(last ?? 0) })}
						empty={p.habits.empty}
						ticks={known.map((row, index) => ({ key: String(row.id), label: tickLabels(known.map((one) => one.date))[index]!, title: row.date }))}
						series={[{ key: score, label: p.scores[score], points: known.map((row) => ({ value: row[score], text: fill(p.habits.value, { n: formatNumber(row[score]!) }) })) }]}
						yTicks={[0, 1, 2, 3, 4, 5].map((value) => ({ value, label: formatNumber(value) }))}
						table={{ showLabel: t.body.showTable, label: p.scores[score], stepHeader: t.body.date }}
					/>
				)}
			</div>
		</SectionCard>
	);
}

function Strength({ lifts }: { lifts: Lift[] }) {
	const [picked, setPicked] = useState(lifts[0]!.exercise);
	const lift = lifts.find((one) => one.exercise === picked) ?? lifts[0]!;
	const values = lift.points.map((point) => point.value);
	const lines = axis(Math.min(...values), Math.max(...values));
	const from = lines[0]!;
	const kilo = (value: number) => fill(p.lifts.kilo, { n: formatNumber(value) });
	return (
		<SectionCard title={p.lifts.title} description={p.lifts.hint}>
			<div className="flex flex-col gap-4">
				{lifts.length > 1 ? <ScrollChips inset="card" label={p.lifts.pick} value={lift.exercise} onChange={setPicked} options={lifts.slice(0, 8).map((one) => ({ value: one.exercise, label: one.exercise }))} /> : null}
				<AreaChart
					title={lift.exercise}
					summary={fill(p.lifts.summary, { name: lift.exercise, n: formatNumber(values.at(-1)!) })}
					empty={p.lifts.empty}
					ticks={lift.points.map((point, index) => ({ key: point.date, label: tickLabels(lift.points.map((one) => one.date))[index]!, title: point.date }))}
					series={[{ key: "max", label: lift.exercise, points: values.map((value) => ({ value: value - from, text: kilo(value) })) }]}
					yTicks={lines.map((value) => ({ value: value - from, label: formatNumber(value) }))}
					note={fill(t.body.chartScale, { from: kilo(from) })}
					table={{ showLabel: t.body.showTable, label: lift.exercise, stepHeader: t.body.date }}
				/>
			</div>
		</SectionCard>
	);
}
