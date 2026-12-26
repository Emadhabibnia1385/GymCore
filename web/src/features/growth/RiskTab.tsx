import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button, EmptyState, ErrorState, PageSkeleton, StatusChip } from "@nyxon/nasim";
import { useState } from "react";
import { FollowUpSheet, type FollowUpTarget } from "@/features/followups";
import { t } from "@/strings";
import { adviceQuery, riskQuery } from "./api";
import type { Draft } from "./CampaignDialog";

const g = t.growth;

export function RiskTab({ onWrite }: { onWrite: (draft: Draft) => void }) {
	const { data, isPending, isError, refetch } = useQuery(riskQuery);
	const words = useQuery(adviceQuery).data?.rows.find((row) => row.key === "at_risk")?.text ?? "";
	const [target, setTarget] = useState<FollowUpTarget | null>(null);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	if (data.length === 0) return <EmptyState title={g.riskNone} description={g.riskHint} />;
	return (
		<>
			<div className="flex flex-wrap items-center justify-between gap-3">
				<p className="text-sm text-muted">{g.riskHint}</p>
				<Button size="sm" isDisabled={data.every((row) => row.contacted)} onPress={() => onWrite({ title: g.tabs.risk, audience: "at_risk", text: words, wantsCode: false })}>{g.messageAll}</Button>
			</div>
			<ul className="grid grid-cols-1 gap-3 lg:grid-cols-2">
				{data.map((row) => (
					<li key={row.person_id} className="flex flex-col justify-between gap-3 rounded-field border border-border bg-surface p-4">
						<div className="flex items-start justify-between gap-3">
							<div className="flex min-w-0 flex-col gap-1">
								<Link to="/students/$id" params={{ id: String(row.person_id) }} className="font-medium underline-offset-4 hover:underline">{row.student}</Link>
								<span className="text-xs text-muted">{row.class_title}</span>
							</div>
							<StatusChip size="sm" tone={row.contacted ? "success" : row.high ? "danger" : "warning"} label={row.contacted ? g.contacted : row.high ? g.high : g.medium} />
						</div>
						<ul className="flex list-inside list-disc flex-col gap-1 text-sm">{row.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul>
						<div className="flex flex-wrap items-center gap-2">
							{row.phone ? <a href={`tel:${row.phone}`} className="inline-flex min-h-9 items-center rounded-field border border-border px-3 text-sm hover:bg-surface-secondary">{g.call}</a> : null}
							<Button size="sm" variant="secondary" onPress={() => setTarget({ name: row.student, personId: row.person_id })}>{g.followUp}</Button>
						</div>
					</li>
				))}
			</ul>
			<FollowUpSheet target={target} onClose={() => setTarget(null)} />
		</>
	);
}
