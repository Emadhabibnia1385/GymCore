import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { AreaChart, EmptyState, ErrorState, PageHeader, PageSkeleton, SectionCard, StatCard, UsageBar } from "@nyxon/nasim";
import { yTicks } from "@/features/dashboard/chart";
import { formatNumber, formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { type Income, incomeQuery } from "./api";

const i = t.platformIncome;

/** What the platform earns: this month, what comes back every month, who leaves, who renews next. */
export function IncomePage() {
	const { data, isPending, isError, refetch } = useQuery({ ...incomeQuery, refetchInterval: 5 * 60_000 });
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	const [last, now] = data.months.slice(-2);
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={i.title} description={i.hint} />
			<div className="grid grid-cols-1 gap-3 min-[480px]:grid-cols-2 xl:grid-cols-4">
				<StatCard label={fill(i.month, { month: now?.label ?? "" })} value={formatToman(now?.income ?? 0)} hint={last ? fill(i.lastMonth, { month: last.label, amount: formatToman(last.income) }) : undefined} />
				<StatCard label={i.monthly} value={formatToman(data.monthly)} hint={i.monthlyHint} />
				<StatCard label={i.paying} value={formatNumber(data.paying)} hint={data.paying ? fill(i.average, { amount: formatToman(Math.round(data.monthly / data.paying)) }) : undefined} />
				<StatCard label={i.expected} value={formatToman(data.expected)} hint={i.expectedHint} />
			</div>
			<SectionCard title={i.chart} description={fill(i.chartHint, { amount: formatToman(data.total) })}><Year months={data.months} /></SectionCard>
			<div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
				<SectionCard title={i.health}>
					<div className="flex flex-col gap-6">
						<Share label={i.converted} hint={i.convertedHint} part={data.converted} of={data.tried} />
						<Share label={i.kept} hint={i.keptHint} part={data.before - data.lost} of={data.before} />
					</div>
				</SectionCard>
				<SectionCard title={i.renewals} description={i.renewalsHint}><Renewals rows={data.renewals} /></SectionCard>
			</div>
		</div>
	);
}

function Year({ months }: { months: Income["months"] }) {
	const best = months.reduce((a, b) => (b.income > a.income ? b : a));
	return (
		<AreaChart
			title={i.chart}
			summary={fill(i.chartSummary, { best: `${best.label} ${best.year}`, amount: formatToman(best.income) })}
			ticks={months.map((row, index) => ({ key: row.key, label: index % 3 === 2 ? row.label : "", title: `${row.label} ${row.year}` }))}
			series={[{ key: "income", label: i.amount, points: months.map((row) => ({ value: row.income, text: formatToman(row.income) })) }]}
			yTicks={yTicks(best.income)}
			empty={i.chartNone}
			table={{ showLabel: i.table, label: i.chart, stepHeader: i.step }}
		/>
	);
}

function Share({ label, hint, part, of }: { label: string; hint: string; part: number; of: number }) {
	const text = { a: formatNumber(part), b: formatNumber(of) };
	return (
		<div className="flex flex-col gap-1">
			<UsageBar warningAt={101} dangerAt={101} label={label} used={part} total={of || null} valueText={of ? `${formatNumber(Math.round((part / of) * 100))}٪` : i.tooSoon} />
			{of ? <p className="text-sm text-muted">{fill(hint, text)}</p> : null}
		</div>
	);
}

function Renewals({ rows }: { rows: Income["renewals"] }) {
	if (!rows.length) return <EmptyState title={i.renewalsNone} />;
	return (
		<ul className="flex flex-col gap-2">
			{rows.map((row) => (
				<li key={row.coach_id}>
					<Link to="/coaches/$id" params={{ id: String(row.coach_id) }} className="flex min-h-14 items-center justify-between gap-3 rounded-field border border-border p-3 outline-none hover:bg-surface-secondary focus-visible:ring-2 focus-visible:ring-focus">
						<span className="flex min-w-0 flex-col">
							<span className="truncate font-medium">{row.name}</span>
							<span className="text-sm text-muted">{row.days_left ? fill(t.platform.left, { n: formatNumber(row.days_left) }) : t.platform.lastDay}</span>
						</span>
						<span className="font-medium tabular-nums">{formatToman(row.amount)}</span>
					</Link>
				</li>
			))}
		</ul>
	);
}
