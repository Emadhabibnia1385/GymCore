import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ConfirmDialog, EmptyState, ErrorState, Notice, PageSkeleton, RowActions, SearchPicker, SectionCard, StatusChip } from "@nyxon/nasim";
import { useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { addRecord, deleteRecord, exerciseImage, exercisesQuery, type ExerciseRecord, recordsQuery } from "./api";
import { RecordDialog } from "./RecordDialog";

const r = t.workouts.record;

/** Every record of one student, by exercise, newest first; the coach adds and removes them. */
export function RecordsTab({ person }: { person: number }) {
	const queryClient = useQueryClient();
	const query = useQuery(recordsQuery(person));
	const exercises = useQuery(exercisesQuery);
	const [adding, setAdding] = useState<{ id: number; name: string } | null>(null);
	const [removing, setRemoving] = useState<ExerciseRecord | null>(null);
	const refresh = () => queryClient.invalidateQueries({ queryKey: recordsQuery(person).queryKey });
	const remove = useMutation({ mutationFn: (row: ExerciseRecord) => deleteRecord(row.id), onSuccess: async () => { setRemoving(null); await refresh(); } });
	if (query.isPending) return <PageSkeleton />;
	if (query.isError) return <ErrorState onRetry={() => void query.refetch()} />;
	return (
		<SectionCard title={r.heading} description={r.tabHint}>
			<div className="flex flex-col gap-5">
				<SearchPicker
					label={r.pick}
					placeholder={t.workouts.build.addHint}
					items={(exercises.data ?? []).filter((one) => one.active).map((one) => ({ id: String(one.id), label: one.name, image: exerciseImage(one) ?? "" }))}
					onPick={(row) => setAdding({ id: Number(row.id), name: row.label })}
				/>
				{query.data.length === 0 ? <EmptyState title={r.none} /> : <RecordList records={query.data} onAdd={setAdding} onRemove={setRemoving} />}
			</div>
			{adding ? <RecordDialog exercise={adding} save={async (body) => { await addRecord(person, body); await refresh(); }} onClose={() => setAdding(null)} /> : null}
			<ConfirmDialog isOpen={removing !== null} onOpenChange={(isOpen) => !isOpen && setRemoving(null)} tone="danger" title={r.removeTitle} description={r.removeBody} confirmLabel={t.manage.deleteGo} isPending={remove.isPending} onConfirm={() => { if (removing) remove.mutate(removing); }}>
				{remove.isError ? <Notice tone="danger" role="alert">{remove.error.message}</Notice> : null}
			</ConfirmDialog>
		</SectionCard>
	);
}

/** One card per exercise: the 1RM that counts on top, the records behind it under it. */
export function RecordList({ records, onAdd, onRemove }: { records: ExerciseRecord[]; onAdd?: (exercise: { id: number; name: string }) => void; onRemove?: (row: ExerciseRecord) => void }) {
	const groups = [...new Set(records.map((row) => row.exercise_id))].map((id) => records.filter((row) => row.exercise_id === id));
	return (
		<ul className="grid grid-cols-1 items-start gap-3 md:grid-cols-2">
			{groups.map((rows) => {
				const newest = rows[0]!;
				return (
					<li key={newest.exercise_id} className="flex flex-col gap-2 rounded-field border border-border p-4">
						<div className="flex items-center justify-between gap-3">
							<bdi className="min-w-0 font-semibold">{newest.exercise}</bdi>
							<span className="flex shrink-0 items-center gap-2">
								<StatusChip size="sm" tone="success" label={fill(r.max, { kg: formatNumber(newest.one_rm) })} />
								{onAdd ? <button type="button" className="rounded-field px-2 text-sm text-accent underline outline-none focus-visible:ring-2 focus-visible:ring-accent" onClick={() => onAdd({ id: newest.exercise_id, name: newest.exercise })}>{r.again}</button> : null}
							</span>
						</div>
						<ul className="flex flex-col text-sm">
							{rows.map((row) => (
								<li key={row.id} className="flex items-center justify-between gap-2 border-t border-separator py-1.5">
									<span className="tabular-nums">{fill(r.line, { kg: formatNumber(row.weight), reps: formatNumber(row.reps) })}</span>
									<span className="flex items-center gap-2 text-xs text-muted">
										{row.by_student && onRemove ? r.byStudent : null}
										<span className="tabular-nums">{row.date}</span>
										{onRemove ? <RowActions label={fill(t.workouts.actionsOf, { name: `${row.exercise} ${row.date}` })} items={[{ id: "remove", label: t.common.delete, tone: "danger" }]} onAction={() => onRemove(row)} /> : null}
									</span>
								</li>
							))}
						</ul>
					</li>
				);
			})}
		</ul>
	);
}
