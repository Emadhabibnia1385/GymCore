import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { AreaChart, BarTable, ColumnChart, EmptyState, ErrorState, PageHeader, PageSkeleton, SectionCard, StatCard, StatusChip } from "@nyxon/nasim";
import { yTicks } from "@/features/dashboard/chart";
import { formatNumber, formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { type Action, type Insights, insightsQuery, type Month } from "./api";
import { CancelRequests, ReasonsCard } from "./ExitsCards";
import { MoneyTabs } from "./MoneyTabs";

const s = t.insights;
const k = s.kpi;
/** Twelve names collide on a phone, so every other month is named; tooltips and tables name them all. */
const axis = (label: string, index: number) => (index % 2 ? label : "");
const percent = (share: number) => fill(s.percent, { n: formatNumber(Math.round(share * 100)) });
const URGENCY = { danger: s.urgent, warning: s.soon, info: s.idea };
// Where each action is done; one without a page here is advice only.
const PLACES: Record<string, "/finance" | "/finance/pricing" | "/followups" | "/finance/analysis"> = {
	old_debt: "/finance", no_expenses: "/finance", loss: "/finance/pricing", cost_jump: "/finance", no_next_price: "/finance",
	low_renewal: "/followups", ask_why: "/followups", raise: "/finance/pricing",
};

export function AnalysisPage() {
	const { data, isPending, isError, refetch } = useQuery(insightsQuery);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	const { renewal, base, forecast } = data;
	const ended = renewal.renewed + renewal.lost;
	if (!base && ended === 0 && data.months.every((row) => row.billed + row.received + row.expenses === 0)) {
		return (
			<div className="flex flex-col gap-4">
				<PageHeader title={s.title} description={s.hint} />
				<MoneyTabs current="analysis" />
				<CancelRequests />
				<EmptyState title={s.emptyTitle} description={s.emptyHint} />
			</div>
		);
	}
	const owing = data.debts.filter((row) => row.count > 0);

	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={s.title} description={s.hint} />
			<MoneyTabs current="analysis" />

			<div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
				<StatCard label={k.renewal} value={renewal.rate === null ? s.fewData : percent(renewal.rate)} hint={renewal.rate === null ? fill(k.renewalFew, { n: formatNumber(ended) }) : fill(k.renewalHint, { renewed: formatNumber(renewal.renewed), n: formatNumber(ended), months: formatNumber(Math.round(data.renewal_days / 30)) })} />
				<StatCard label={k.perStudent} value={base?.per_student ? formatToman(base.per_student) : s.fewData} hint={base?.per_student ? fill(k.perStudentHint, { months: formatNumber(base.months) }) : k.perStudentNone} />
				<StatCard label={k.forecast} value={formatToman(forecast.expected ?? forecast.full)} hint={fill(forecast.expected === null ? k.forecastFull : k.forecastHint, { n: formatNumber(forecast.courses), full: formatToman(forecast.full) })} />
				<StatCard label={k.breakEven} value={base?.break_even ? fill(k.breakEvenValue, { n: formatNumber(base.break_even) }) : s.fewData} hint={base?.break_even ? fill(k.breakEvenHint, { n: formatNumber(Math.round(base.payers)) }) : k.breakEvenNone} />
			</div>

			<CancelRequests />
			<SectionCard title={s.actions}>
				{data.actions.length === 0 ? <EmptyState title={s.actionsNone} /> : <ul className="grid grid-cols-1 gap-3 lg:grid-cols-2">{data.actions.map((row) => <ActionRow key={row.key} action={row} />)}</ul>}
			</SectionCard>

			<div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
				<SectionCard title={s.flow}><FlowChart data={data} /></SectionCard>
				<SectionCard title={s.renewals}><RenewalChart months={data.months} /></SectionCard>
				<ReasonsCard />
				<div className="flex min-w-0 flex-col gap-4">
					<SectionCard title={s.byClass}>
						<BarTable title={s.byClass} hideTitle labelHeader={s.className} valueHeaders={[s.renewed, s.lost]} empty={s.byClassNone} tone="success" rows={data.classes.map((row) => ({ key: row.title, label: row.title, value: row.renewed, cells: [formatNumber(row.renewed), formatNumber(row.lost)] }))} />
					</SectionCard>
					<SectionCard title={s.debts} description={s.debtsHint}>
						<BarTable title={s.debts} hideTitle labelHeader={s.age} valueHeaders={[s.count, s.amount]} empty={s.debtsNone} rows={owing.map((row) => ({ key: row.key, label: row.label, value: row.amount, cells: [formatNumber(row.count), formatToman(row.amount)] }))} />
					</SectionCard>
				</div>
			</div>
		</div>
	);
}

function ActionRow({ action }: { action: Action }) {
	const to = PLACES[action.key];
	return (
		<li className="flex flex-col items-start gap-2 rounded-field border border-border p-4">
			<span className="flex flex-wrap items-center gap-2"><StatusChip size="sm" tone={action.tone} label={URGENCY[action.tone]} /><span className="font-medium">{action.title}</span></span>
			<span className="text-sm text-muted">{action.body}</span>
			{to ? <Link to={to} aria-label={`${s.open}: ${action.title}`} className="text-sm text-accent underline">{s.open}</Link> : null}
		</li>
	);
}

function FlowChart({ data }: { data: Insights }) {
	const figure = (value: number) => ({ value, text: formatToman(value) });
	return (
		<AreaChart
			title={s.flow}
			summary={s.flowSummary}
			note={s.flowNote}
			empty={s.flowEmpty}
			ticks={data.months.map((row, index) => ({ key: String(index), label: axis(row.label, index), title: row.label }))}
			series={[
				{ key: "received", label: s.received, points: data.months.map((row) => figure(row.received)) },
				{ key: "billed", label: s.billed, points: data.months.map((row) => figure(row.billed)) },
			]}
			yTicks={yTicks(Math.max(0, ...data.months.flatMap((row) => [row.billed, row.received])))}
			table={{ showLabel: s.showTable, label: s.tableLabel, stepHeader: s.month }}
		/>
	);
}

function line(row: Month): string {
	if (row.renewed + row.lost + row.pending === 0) return fill(s.renewalsNone, { label: row.label });
	const text = fill(s.renewalsLine, { label: row.label, renewed: formatNumber(row.renewed), lost: formatNumber(row.lost) });
	return row.pending ? fill(s.renewalsPending, { line: text, n: formatNumber(row.pending) }) : text;
}

function RenewalChart({ months }: { months: Month[] }) {
	const share = (row: Month) => (row.renewed + row.lost ? Math.round((100 * row.renewed) / (row.renewed + row.lost)) : null);
	return (
		<ColumnChart
			title={s.renewals}
			summary={s.renewalsSummary}
			showSummary
			empty={s.renewalsEmpty}
			tone="success"
			points={months.map((row, index) => ({ key: String(index), label: axis(row.label, index), value: share(row), tooltip: line(row) }))}
			table={{ showLabel: s.showTable, label: s.renewals, columns: [s.month, s.renewed, s.lost], rows: months.map((row, index) => ({ key: String(index), cells: [row.label, formatNumber(row.renewed), formatNumber(row.lost)] })) }}
		/>
	);
}
