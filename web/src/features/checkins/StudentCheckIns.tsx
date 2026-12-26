import { useQuery } from "@tanstack/react-query";
import { EmptyState, ErrorState, PageSkeleton } from "@nyxon/nasim";
import { t } from "@/strings";
import { studentCheckInsQuery } from "./api";
import { CheckInItem } from "./CheckInItem";

/** A student's weeks on their profile. */
export function StudentCheckIns({ id }: { id: number }) {
	const { data, isPending, isError, refetch } = useQuery(studentCheckInsQuery(id));
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	if (data.length === 0) return <EmptyState title={t.checkin.studentNone} />;
	return <ul className="flex flex-col gap-3">{data.map((row) => <CheckInItem key={row.id} row={row} named={false} />)}</ul>;
}
