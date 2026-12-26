import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button, EmptyState, ErrorState, PageSkeleton, SectionCard, UsageBar } from "@nyxon/nasim";
import { formatNumber, formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { adviceQuery, type Goal, type Suggestion } from "./api";
import type { Draft } from "./CampaignDialog";
import type { GrowthTab } from "./tabs";

const g = t.growth;

export function AdviceTab({ onWrite, onTab }: { onWrite: (draft: Draft) => void; onTab: (tab: GrowthTab) => void }) {
	const { data, isPending, isError, refetch } = useQuery(adviceQuery);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	return (
		<>
			{data.goal.goal > 0 ? <GoalCard goal={data.goal} /> : null}
			<SectionCard title={g.todo}>
				{data.rows.length === 0 ? <EmptyState title={g.todoNone} /> : (
					<ul className="grid grid-cols-1 gap-3 lg:grid-cols-2">
						{data.rows.map((row) => <Advice key={row.key} row={row} onWrite={onWrite} onTab={onTab} />)}
					</ul>
				)}
			</SectionCard>
		</>
	);
}

function GoalCard({ goal }: { goal: Goal }) {
	return (
		<SectionCard title={g.goal}>
			<UsageBar
				warningAt={101}
				dangerAt={101}
				label={formatToman(goal.income)}
				used={Math.max(0, Math.min(goal.income, goal.goal))}
				total={goal.goal}
				valueText={fill(g.goalOf, { goal: formatToman(goal.goal) })}
			/>
			<p className="mt-2 text-sm text-muted">{goal.left === 0 ? g.goalDone : fill(g.goalLeft, { left: formatToman(goal.left), day: formatToman(goal.per_day), n: formatNumber(goal.days) })}</p>
		</SectionCard>
	);
}

function Advice({ row, onWrite, onTab }: { row: Suggestion; onWrite: (draft: Draft) => void; onTab: (tab: GrowthTab) => void }) {
	const { audience, text } = row;
	return (
		<li className="flex flex-col justify-between gap-3 rounded-field border border-border p-4">
			<div className="flex flex-col gap-1">
				<h3 className="font-medium">{row.title}</h3>
				<p className="text-sm text-muted">{row.body}</p>
			</div>
			<div className="flex flex-wrap items-center gap-2">
				{audience && text ? <Button size="sm" onPress={() => onWrite({ title: row.title, audience, text, wantsCode: row.wants_code })}>{g.write}</Button> : null}
				{row.key === "at_risk" ? <Button size="sm" variant="secondary" onPress={() => onTab("risk")}>{g.see}</Button> : null}
				{row.link === "settings" ? <Button size="sm" variant="secondary" onPress={() => onTab("settings")}>{g.turnOn}</Button>
					: row.link ? <Link to={row.link} className="inline-flex"><Button size="sm" variant="secondary">{g.open}</Button></Link> : null}
			</div>
		</li>
	);
}
