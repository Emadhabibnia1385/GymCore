import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button, Collapsible, ErrorState, SectionCard, SkeletonRows } from "@nyxon/nasim";
import { useState } from "react";
import { myBodyQuery } from "@/features/body/api";
import { useSections } from "@/features/brand";
import { mineQuery } from "@/features/checkins/api";
import { fill, t } from "@/strings";
import { MyAnalyses } from "./AnalysisCard";
import { myProgressQuery, type ProgressPage } from "./api";
import { CheckInDialog } from "./CheckInDialog";
import { GoalsCard } from "./GoalsCard";
import { HabitCharts, hasHabits } from "./HabitCharts";
import { ReportsCard } from "./ReportsCard";
import { SignalsCard } from "./SignalsCard";
import { FatCard } from "./StudentProgress";
import { ThisMonth } from "./ThisMonth";

const s = t.progress.send;
const lastLine = (data: ProgressPage) => (data.last_date ? fill(s.cardLast, { date: data.last_date }) : s.cardFirst);

/** The student's own month: send the report, then the goal, the signals and what the coach said. */
export function MyProgress() {
	const query = useQuery(myProgressQuery);
	const rows = useQuery(myBodyQuery).data?.measurements ?? [];
	const weekly = useQuery(mineQuery);
	const [isSending, setSending] = useState(false);
	if (query.isPending) return <SkeletonRows />;
	if (query.isError) return <ErrorState onRetry={() => void query.refetch()} />;
	const data = query.data;
	return (
		<div className="flex flex-col gap-4">
			<ThisMonth goals={data.goals} rows={rows} />
			<SectionCard title={data.is_due ? s.cardTitle : t.progress.report.title} description={data.is_due || !data.due_date ? lastLine(data) : fill(s.next, { date: data.due_date })} actions={<Button size="sm" isDisabled={weekly.isPending} variant={data.is_due ? "primary" : "secondary"} onPress={() => setSending(true)}>{s.open}</Button>} />
			<MyAnalyses analyses={data.analyses} />
			<GoalsCard goals={data.goals} rows={rows} request={data.request} />
			<SignalsCard signals={data.signals} />
			<ReportsCard rows={data.check_ins} />
			{hasHabits(data) ? <Collapsible title={t.progress.now.more}><HabitCharts data={data} /></Collapsible> : null}
			<FatCard value={data.body_fat} />
			{isSending ? <CheckInDialog week={weekly.data?.current ?? null} onClose={() => setSending(false)} /> : null}
		</div>
	);
}

/** One line on the student's first page when the month's report is due; otherwise nothing. */
export function ReportNotice() {
	const { data } = useQuery(myProgressQuery);
	const isShown = useSections();
	if (!data?.is_due || !isShown("progress")) return null;
	return (
		<Link to="/progress" className="flex items-center justify-between gap-3 rounded-2xl border border-accent bg-accent/10 p-4 outline-none focus-visible:ring-2 focus-visible:ring-accent">
			<span className="flex flex-col"><span className="font-medium">{s.cardTitle}</span><span className="text-sm text-muted">{lastLine(data)}</span></span>
			<span className="shrink-0 rounded-field bg-accent px-3 py-1.5 text-sm font-medium text-accent-foreground">{s.open}</span>
		</Link>
	);
}
