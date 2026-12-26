import { useQuery } from "@tanstack/react-query";
import { ErrorState, PageSkeleton, StatCard } from "@nyxon/nasim";
import { bodyQuery } from "@/features/body/api";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { AnalysisCard } from "./AnalysisCard";
import { progressQuery } from "./api";
import { GoalsCard } from "./GoalsCard";
import { HabitCharts } from "./HabitCharts";
import { ReportsCard } from "./ReportsCard";
import { SignalsCard } from "./SignalsCard";

export function FatCard({ value }: { value: number | null }) {
	return value === null ? null : <StatCard label={t.progress.fat} value={fill(t.progress.fatValue, { n: formatNumber(value) })} hint={t.progress.fatHint} />;
}

/** The coach's reading of one student: what needs them first, then goals, reports and charts. */
export function StudentProgress({ id, name }: { id: number; name: string }) {
	const query = useQuery(progressQuery(id));
	const rows = useQuery(bodyQuery(id)).data?.measurements ?? [];
	if (query.isPending) return <PageSkeleton />;
	if (query.isError) return <ErrorState onRetry={() => void query.refetch()} />;
	const data = query.data;
	return (
		<div className="flex flex-col gap-4">
			<SignalsCard signals={data.signals} />
			<GoalsCard goals={data.goals} rows={rows} request={data.request} person={id} />
			<AnalysisCard person={id} analyses={data.analyses} isReady={data.ai_ready} />
			<ReportsCard rows={data.check_ins} name={name} />
			<HabitCharts data={data} />
			<FatCard value={data.body_fat} />
		</div>
	);
}
