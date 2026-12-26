import { useQuery } from "@tanstack/react-query";
import { Button, EmptyState, ErrorState, KeyValueList, LtrText, PageSkeleton, StatusChip } from "@nyxon/nasim";
import { formatNumber, formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { campaignsQuery } from "./api";
import type { Draft } from "./CampaignDialog";

const g = t.growth;

export function CampaignsTab({ onWrite }: { onWrite: (draft: Draft) => void }) {
	const { data, isPending, isError, refetch } = useQuery(campaignsQuery);
	const start = <Button size="sm" onPress={() => onWrite({ title: "", audience: "all", text: "", wantsCode: false })}>{g.newCampaign}</Button>;
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	return (
		<>
			<div className="flex flex-wrap items-center justify-between gap-3"><p className="text-sm text-muted">{g.campaignsHint}</p>{start}</div>
			{data.length === 0 ? <EmptyState title={g.campaignsNone} description={g.campaignsNoneHint} /> : (
				<ul className="flex flex-col gap-3">
					{data.map((row) => (
						<li key={row.id} className="flex flex-col gap-3 rounded-field border border-border bg-surface p-4">
							<div className="flex flex-wrap items-start justify-between gap-2">
								<div className="flex min-w-0 flex-col">
									<span className="font-medium">{row.title}</span>
									<span className="text-xs text-muted">{fill(g.sentTo, { n: formatNumber(row.recipients), date: row.date })}</span>
								</div>
								<span className="flex flex-wrap gap-2">
									<StatusChip size="sm" tone="neutral" label={row.audience_label} />
									{row.code ? <LtrText className="font-mono text-sm font-bold">{row.code}</LtrText> : null}
								</span>
							</div>
							<p className="line-clamp-3 whitespace-pre-line text-sm text-muted">{row.text}</p>
							<KeyValueList
								layout="grid"
								items={[
									{ label: g.delivered, value: formatNumber(row.delivered), numeric: true },
									row.failed > 0 && { label: g.failed, value: formatNumber(row.failed), numeric: true },
									{ label: g.returned, value: formatNumber(row.returned), numeric: true },
									{ label: g.revenue, value: formatToman(row.revenue), numeric: true },
								]}
							/>
						</li>
					))}
				</ul>
			)}
		</>
	);
}
