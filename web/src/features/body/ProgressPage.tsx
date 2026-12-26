import { useQuery } from "@tanstack/react-query";
import { ErrorState, PageHeader, PageSkeleton, SectionCard } from "@nyxon/nasim";
import { myRecordsQuery, RecordList } from "@/features/workouts";
import { MyProgress } from "@/features/progress";
import { t } from "@/strings";
import { myBodyQuery } from "./api";
import { ProfileFacts, ProgressView } from "./ProgressView";

/** The student's own progress; read-only, the coach writes it. */
export function ProgressPage() {
	const { data, isPending, isError, refetch } = useQuery(myBodyQuery);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={t.body.title} description={t.body.hint} />
			<MyProgress />
			<ProgressView data={data} base="/api/me" />
			<MyRecords />
			<SectionCard title={t.body.profile}><ProfileFacts profile={data.profile} /></SectionCard>
		</div>
	);
}

/** The student's own records; they add one from the exercise in their program. */
function MyRecords() {
	const { data } = useQuery(myRecordsQuery);
	return data?.length ? <SectionCard title={t.workouts.record.mine}><RecordList records={data} /></SectionCard> : null;
}
