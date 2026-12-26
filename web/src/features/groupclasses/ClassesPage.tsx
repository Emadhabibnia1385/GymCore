import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, Collapsible, ConfirmDialog, EmptyState, ErrorState, LinkButton, Notice, PageHeader, PageSkeleton, RowActions, SwitchField, UsageBar } from "@nyxon/nasim";
import { useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { callOff, deleteClass, type GroupClass, groupClassesQuery, removeGuest, setCame } from "./api";
import { ClassForm } from "./ClassForm";
import { ClassHead } from "./ClassHead";

const g = t.groupClasses;

export function ClassesPage() {
	const queryClient = useQueryClient();
	const { data, isPending, isError, refetch } = useQuery(groupClassesQuery);
	const [editing, setEditing] = useState<GroupClass | "new" | null>(null);
	const [ending, setEnding] = useState<GroupClass | null>(null);
	const refresh = () => queryClient.invalidateQueries({ queryKey: groupClassesQuery.queryKey });
	const took = (row: GroupClass) => queryClient.setQueryData(groupClassesQuery.queryKey, (now) => now?.map((one) => (one.id === row.id ? row : one)));
	const end = useMutation({ mutationFn: (row: GroupClass): Promise<unknown> => (hasAnyone(row) ? callOff(row.id) : deleteClass(row.id)), onSuccess: refresh, onSettled: () => setEnding(null) });
	const guest = useMutation({ mutationFn: ({ row, person, came }: { row: GroupClass; person: number; came: boolean | null }) => (came === null ? removeGuest(row.id, person) : setCame(row.id, person, came)), onSuccess: took });
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	const error = end.error ?? guest.error;
	const calls = ending !== null && hasAnyone(ending);
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={g.title} description={g.hintCoach} actions={<div className="flex flex-wrap gap-2"><LinkButton size="sm" variant="secondary" href="/door-screen">{g.doorTitle}</LinkButton><Button size="sm" onPress={() => setEditing("new")}>{g.newClass}</Button></div>} />
			{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
			{data.length === 0 ? <EmptyState title={g.none} description={g.noneCoachHint} action={{ label: g.newClass, onPress: () => setEditing("new") }} /> : (
				<ul className="grid grid-cols-1 items-start gap-3 lg:grid-cols-2">
					{data.map((row) => (
						<li key={row.id} className="flex flex-col gap-3 rounded-2xl border border-border bg-surface p-4">
							<div className="flex items-start justify-between gap-2">
								<ClassHead row={row} />
								{row.cancelled ? null : <RowActions label={row.title} items={[...(row.started ? [] : [{ id: "edit", label: g.editClass }]), { id: "end", label: hasAnyone(row) ? g.callOff : g.remove, tone: "danger" }]} onAction={(id) => (id === "edit" ? setEditing(row) : setEnding(row))} />}
							</div>
							<UsageBar warningAt={101} dangerAt={101} label={g.guests} used={row.booked} total={row.capacity} valueText={fill(g.filled, { n: formatNumber(row.booked), total: formatNumber(row.capacity) })} />
							{hasAnyone(row) ? <Collapsible title={g.guestList}><Guests row={row} onGuest={(person, came) => guest.mutate({ row, person, came })} /></Collapsible> : <p className="text-sm text-muted">{g.guestsNone}</p>}
						</li>
					))}
				</ul>
			)}
			{editing ? <ClassForm row={editing === "new" ? null : editing} onClose={() => setEditing(null)} onSaved={async () => { await refresh(); setEditing(null); }} /> : null}
			<ConfirmDialog isOpen={ending !== null} onOpenChange={(open) => !open && setEnding(null)} tone="danger" title={calls ? g.callOffTitle : g.removeTitle} description={calls ? g.callOffBody : g.removeBody} confirmLabel={calls ? g.callOff : g.remove} isPending={end.isPending} onConfirm={() => { if (ending) end.mutate(ending); }} />
		</div>
	);
}

const hasAnyone = (row: GroupClass) => row.guests.length + row.queue.length > 0;

function Guests({ row, onGuest }: { row: GroupClass; onGuest: (person: number, came: boolean | null) => void }) {
	return (
		<div className="flex flex-col gap-4">
			<ul className="flex flex-col gap-2">
				{row.guests.map((guest) => (
					<li key={guest.person_id} className="flex items-center justify-between gap-2">
						<SwitchField label={guest.name} value={guest.came} onChange={(came) => onGuest(guest.person_id, came)} />
						{row.started ? null : <Button size="sm" variant="ghost" aria-label={fill(g.removeGuest, { name: guest.name })} onPress={() => onGuest(guest.person_id, null)}>{g.cancel}</Button>}
					</li>
				))}
			</ul>
			{row.queue.length ? (
				<div className="flex flex-col gap-1">
					<h4 className="text-sm font-semibold">{g.queue}</h4>
					<ol className="list-decimal ps-5 text-sm">{row.queue.map((guest) => <li key={guest.person_id}>{guest.name}</li>)}</ol>
				</div>
			) : null}
		</div>
	);
}
