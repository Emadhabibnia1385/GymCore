import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, EmptyState, ErrorState, LinkButton, Notice, PageHeader, PageSkeleton, SectionCard, StatusChip } from "@nyxon/nasim";
import { useState } from "react";
import { myWaitingQuery } from "@/features/waiting";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { bookClass, cancelBooking, type MyClass, myClassesQuery } from "./api";
import { ClassHead } from "./ClassHead";

const g = t.groupClasses;

export function MyClassesPage() {
	const queryClient = useQueryClient();
	const { data, isPending, isError, refetch } = useQuery(myClassesQuery);
	const [leaving, setLeaving] = useState<MyClass | null>(null);
	const act = useMutation({
		mutationFn: ({ row, books }: { row: MyClass; books: boolean }) => (books ? bookClass(row.id) : cancelBooking(row.id)),
		onSuccess: ({ row }) => queryClient.setQueryData(myClassesQuery.queryKey, (now) => now?.map((one) => (one.id === row.id ? row : one))),
		onError: () => void refetch(), // someone else took the place meanwhile
		onSettled: () => setLeaving(null),
	});
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={g.title} description={g.hintStudent} actions={<LinkButton size="sm" variant="secondary" href="/door">{g.arriveTitle}</LinkButton>} />
			{act.isError ? <Notice tone="danger" role="alert">{act.error.message}</Notice> : null}
			{act.isSuccess ? <Notice tone="success" role="status">{act.data.message}</Notice> : null}
			{data.length === 0 ? <EmptyState title={g.none} /> : (
				<ul className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
					{data.map((row) => (
						<li key={row.id} className="flex flex-col justify-between gap-4 rounded-2xl border border-border bg-surface p-4">
							<ClassHead row={row} />
							<Mine row={row} isPending={act.isPending && act.variables.row.id === row.id} onBook={() => act.mutate({ row, books: true })} onLeave={() => setLeaving(row)} />
						</li>
					))}
				</ul>
			)}
			<ConfirmDialog isOpen={leaving !== null} onOpenChange={(open) => !open && setLeaving(null)} title={fill(g.cancelTitle, { title: leaving?.title ?? "" })} description={leaving?.mine === "BOOKED" ? g.cancelBody : undefined} confirmLabel={leaving?.mine === "WAITING" ? g.leaveQueue : g.cancel} isPending={act.isPending} onConfirm={() => { if (leaving) act.mutate({ row: leaving, books: false }); }} />
		</div>
	);
}

function Mine({ row, isPending, onBook, onLeave }: { row: MyClass; isPending: boolean; onBook: () => void; onLeave: () => void }) {
	if (row.came) return <StatusChip tone="success" label={g.cameChip} />;
	if (row.cancelled || (row.started && !row.mine)) return null;
	if (!row.mine) return <Button isPending={isPending} variant={row.booked < row.capacity ? "primary" : "secondary"} onPress={onBook}>{row.booked < row.capacity ? g.book : g.wait}</Button>;
	return (
		<div className="flex flex-col gap-2">
			<div className="flex flex-wrap items-center justify-between gap-2">
				<StatusChip tone={row.mine === "BOOKED" ? "success" : "info"} label={row.mine === "BOOKED" ? g.booked : fill(g.waiting, { n: formatNumber(row.queue ?? 0) })} />
				{row.may_cancel ? <Button size="sm" variant="ghost" onPress={onLeave}>{row.mine === "BOOKED" ? g.cancel : g.leaveQueue}</Button> : null}
			</div>
			{row.mine === "BOOKED" && !row.started ? <span className="text-xs text-muted">{row.may_cancel ? (row.cancel_hours ? fill(g.cancelUntil, { n: formatNumber(row.cancel_hours) }) : null) : g.tooLate}</span> : null}
		</div>
	);
}

/** On the athlete's home: the next class they have a place in. */
export function NextClassCard() {
	const hasAny = useQuery(myWaitingQuery).data?.classes ?? false;
	const next = useQuery({ ...myClassesQuery, enabled: hasAny }).data?.find((row) => row.mine === "BOOKED" && !row.cancelled && !row.came);
	return next ? <SectionCard title={g.homeNext} actions={<LinkButton size="sm" variant="secondary" href="/group-classes">{g.title}</LinkButton>}><ClassHead row={next} /></SectionCard> : null;
}
