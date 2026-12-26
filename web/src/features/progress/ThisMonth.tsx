import { SectionCard, StatCard, UsageBar } from "@nyxon/nasim";
import { type Measurement, type Size, withUnit } from "@/features/body/api";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { Goal } from "./api";
import { lastChange } from "./goalPath";

const n = t.progress.now;

/** The one thing the student opens the page for: what changed since last time, and how far the goal is. */
export function ThisMonth({ goals, rows }: { goals: Goal[]; rows: Measurement[] }) {
	const sizes: Size[] = goals.length > 0 ? goals.map((goal) => goal.metric) : ["weight", "waist"];
	const known = sizes.map((size) => ({ size, now: lastChange(rows, size), goal: goals.find((goal) => goal.metric === size) })).filter((one) => one.now !== null);
	if (known.length === 0) return null;
	return (
		<SectionCard title={n.title}>
			<div className="grid grid-cols-2 gap-3 *:only:col-span-full lg:grid-cols-4">
				{known.map(({ size, now, goal }) => (
					<StatCard
						key={size}
						label={t.body.fields[size]}
						value={withUnit(now!.latest, size)}
						hint={now!.date === null ? n.first : now!.change === 0 ? fill(n.same, { date: now!.date }) : fill(n.since, { change: `${now!.change > 0 ? "+" : "−"}${formatNumber(Math.abs(now!.change))}`, date: now!.date })}
						footer={goal ? <UsageBar size="compact" warningAt={101} dangerAt={101} label={n.way} used={goal.percent} total={100} valueText={fill(t.progress.goals.percent, { n: formatNumber(goal.percent) })} /> : undefined}
					/>
				))}
			</div>
		</SectionCard>
	);
}
