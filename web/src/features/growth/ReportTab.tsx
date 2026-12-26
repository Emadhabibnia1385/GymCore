import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { BarTable, EmptyState, ErrorState, PageSkeleton, SectionCard, StatCard } from "@nyxon/nasim";
import { useState } from "react";
import { ScrollChips } from "@/shared/ScrollChips";
import { formatNumber, formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { salesReportQuery } from "./api";

const g = t.growth;

export function ReportTab() {
	const [days, setDays] = useState("90");
	const { data, isPending, isError, refetch } = useQuery({ ...salesReportQuery(days), placeholderData: keepPreviousData });
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	const states = [[g.waitingReceipt, data.waiting_receipt], [g.waitingReview, data.waiting_review], [g.paidCol, data.paid], [g.cancelled, data.cancelled]] as const;
	return (
		<>
			<ScrollChips label={g.period} value={days} onChange={setDays} options={Object.entries(g.periods).map(([value, label]) => ({ value, label }))} />
			<div className="grid grid-cols-1 gap-3 min-[480px]:grid-cols-2 xl:grid-cols-3">
				<StatCard label={g.kpiRevenue} value={formatToman(data.revenue)} />
				<StatCard label={g.kpiOrders} value={formatNumber(data.paid)} hint={fill(g.kpiOrdersHint, { n: formatNumber(data.orders) })} />
				<StatCard label={g.kpiAverage} value={formatToman(data.average)} />
				<StatCard label={g.kpiLeads} value={formatNumber(data.won)} hint={fill(g.kpiLeadsHint, { n: formatNumber(data.leads) })} />
				<StatCard label={g.kpiPipeline} value={formatToman(data.pipeline)} hint={fill(g.kpiPipelineHint, { n: formatNumber(data.open_leads) })} />
				<StatCard label={g.kpiDiscount} value={formatToman(data.discount)} />
			</div>
			<div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
				<SectionCard title={g.sources}>
					<BarTable title={g.sources} hideTitle labelHeader={g.source} valueHeaders={[g.leads, g.won, g.paidSoFar]} empty={g.none} rows={data.sources.map((row) => ({ key: row.source, label: row.label, value: row.leads, cells: [formatNumber(row.leads), formatNumber(row.won), formatToman(row.revenue)] }))} />
				</SectionCard>
				<SectionCard title={g.products}>
					<BarTable title={g.products} hideTitle labelHeader={g.productCol} valueHeaders={[g.paidCol, g.revenue]} empty={g.none} rows={data.products.map((row) => ({ key: row.title, label: row.title, value: Math.max(row.revenue, 0), cells: [formatNumber(row.paid), formatToman(row.revenue)] }))} />
				</SectionCard>
				<SectionCard title={g.orderState}>
					<BarTable title={g.orderState} hideTitle labelHeader={g.orderState} valueHeaders={[g.count]} empty={g.none} tone="info" rows={data.orders === 0 ? [] : states.map(([label, value]) => ({ key: label, label, value, cells: [formatNumber(value)] }))} />
				</SectionCard>
				<SectionCard title={g.lost}>
					<BarTable title={g.lost} hideTitle labelHeader={g.reason} valueHeaders={[g.count]} empty={g.lostNone} tone="info" rows={data.lost.map((row) => ({ key: row.reason, label: row.label, value: row.count, cells: [formatNumber(row.count)] }))} />
				</SectionCard>
				<SectionCard title={g.referrers}>
					{data.referrers.length === 0 ? <EmptyState title={g.none} /> : (
						<ul className="flex flex-col gap-2">
							{data.referrers.map((row) => (
								<li key={row.person_id}>
									<Link to="/students/$id" params={{ id: String(row.person_id) }} className="flex items-center justify-between gap-3 rounded-field border border-border p-3 hover:bg-surface-secondary">
										<span className="font-medium">{row.name}</span>
										<span className="text-sm text-muted">{fill(g.friends, { n: formatNumber(row.friends) })}</span>
									</Link>
								</li>
							))}
						</ul>
					)}
				</SectionCard>
			</div>
		</>
	);
}
