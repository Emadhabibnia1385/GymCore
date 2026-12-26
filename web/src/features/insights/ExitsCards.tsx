import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { BarTable, Button, EmptyState, Notice, SectionCard, StatusChip } from "@nyxon/nasim";
import { formatNumber, formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { type ExitRequest, exitsQuery, markStayed } from "./api";

const e = t.insights.exits;
const money = (row: ExitRequest) => (row.refund ? fill(e.refund, { amount: formatToman(row.refund) }) : row.owed ? fill(e.owed, { amount: formatToman(row.owed) }) : e.even);

/** Students waiting for an answer to their request to stop; nothing when nobody waits. */
export function CancelRequests() {
	const queryClient = useQueryClient();
	const { data } = useQuery(exitsQuery);
	const stay = useMutation({ mutationFn: markStayed, onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin"] }) });
	if (!data?.requests.length) return null;
	return (
		<div id="cancels">
			<SectionCard title={e.requests} description={e.requestsHint}>
				{stay.isError ? <Notice tone="danger" role="alert">{stay.error.message}</Notice> : null}
				<ul className="flex flex-col gap-3">
					{data.requests.map((row) => (
						<li key={row.id} className="flex flex-wrap items-center justify-between gap-3 rounded-field border border-border p-4">
							<span className="flex min-w-0 flex-col gap-1">
								<span className="flex flex-wrap items-center gap-2"><Link to="/students/$id" params={{ id: String(row.person_id) }} className="font-medium underline-offset-4 hover:underline">{row.student}</Link><StatusChip size="sm" tone="warning" label={row.reason_label} /></span>
								<span className="text-sm text-muted">{row.class_title} · {row.date}</span>
								{row.note ? <span className="text-sm">«{row.note}»</span> : null}
								<span className="text-sm text-muted">{fill(e.settle, { used: formatToman(row.used), paid: formatToman(row.paid) })} {money(row)}</span>
							</span>
							<span className="flex items-center gap-2">
								<Button size="sm" aria-label={`${e.stayed} ${row.student}`} isPending={stay.isPending && stay.variables === row.id} onPress={() => stay.mutate(row.id)}>{e.stayed}</Button>
								<Link to="/courses/$id" params={{ id: String(row.course_id) }} className="text-sm text-accent underline">{e.course}</Link>
							</span>
						</li>
					))}
				</ul>
			</SectionCard>
		</div>
	);
}

/** Why students left, and what they said in their own words. */
export function ReasonsCard() {
	const { data } = useQuery(exitsQuery);
	if (!data) return null;
	return (
		<SectionCard title={e.reasons} description={data.total + data.stayed > 0 ? fill(e.reasonsHint, { n: formatNumber(data.total), stayed: formatNumber(data.stayed) }) : undefined}>
			{data.total === 0 ? <EmptyState title={e.reasonsNone} /> : (
				<div className="flex flex-col gap-4">
					<BarTable title={e.reasons} hideTitle labelHeader={e.reason} valueHeaders={[e.people, e.share]} empty={e.reasonsNone} tone="info" rows={data.reasons.map((row) => ({ key: row.key, label: row.label, value: row.count, cells: [formatNumber(row.count), fill(t.insights.percent, { n: formatNumber(Math.round((100 * row.count) / data.total)) })] }))} />
					{data.said.length > 0 ? (
						<div className="flex flex-col gap-2">
							<h3 className="text-sm font-medium">{e.said}</h3>
							<ul className="flex flex-col gap-2">
								{data.said.map((row) => (
									<li key={row.id} className="flex flex-col rounded-field border border-border p-3 text-sm">
										<span>«{row.note}»</span>
										<span className="text-xs text-muted">{row.student} · {row.class_title} · {row.reason_label} · {row.date}</span>
									</li>
								))}
							</ul>
						</div>
					) : null}
				</div>
			)}
		</SectionCard>
	);
}
