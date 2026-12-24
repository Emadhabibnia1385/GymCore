import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useBlocker } from "@tanstack/react-router";
import { Button, ConfirmDialog, DateField, DecisionBar, ErrorState, Notice, PageHeader, PageSkeleton, SearchPicker, SectionCard, StatusChip, TextAreaField, TextField } from "@nyxon/nasim";
import { useMemo, useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { addRecord, type Exercise, exerciseImage, exercisesQuery, newestOf, recordsQuery, saveWorkout, SECTIONS, sendWorkout, unsendWorkout, workoutQuery, type Section, type Workout } from "./api";
import { copyItem, type Draft, type DraftItem, moveItem, newItem, toBody, toDraft } from "./draft";
import { type ExerciseOption, ItemEditor } from "./ItemEditor";
import { GroupSelects } from "./GroupFilter";
import { ALL_GROUPS, type Groups, inGroups } from "./groups";
import { RecordDialog } from "./RecordDialog";

const b = t.workouts.build;

export function BuilderPage({ id }: { id: number }) {
	// The draft belongs to this screen: a refetch behind it would throw away what is being typed.
	const query = useQuery({ ...workoutQuery(id), refetchOnWindowFocus: false, staleTime: Number.POSITIVE_INFINITY });
	if (query.isPending) return <PageSkeleton />;
	if (query.isError) return <ErrorState as="h1" onRetry={() => void query.refetch()} />;
	return <Builder key={id} workout={query.data} />;
}

function Builder({ workout }: { workout: Workout }) {
	const queryClient = useQueryClient();
	const exercises = useQuery(exercisesQuery);
	const recorded = useQuery(recordsQuery(workout.person_id));
	const records = useMemo(() => newestOf(recorded.data ?? []), [recorded.data]);
	const [recording, setRecording] = useState<Exercise | null>(null);
	const [draft, setDraft] = useState<Draft>(() => toDraft(workout));
	const [dirty, setDirty] = useState(false);
	const [asking, setAsking] = useState<"send" | "unsend" | null>(null);
	const change = (patch: Partial<Draft>) => {
		setDraft((now) => ({ ...now, ...patch }));
		setDirty(true);
	};
	const changeItems = (update: (items: DraftItem[]) => DraftItem[]) => {
		setDraft((now) => ({ ...now, items: update(now.items) }));
		setDirty(true);
	};
	const blocker = useBlocker({ shouldBlockFn: () => dirty, enableBeforeUnload: () => dirty, withResolver: true });

	const store = async () => {
		const saved = await saveWorkout(workout.id, toBody(draft));
		queryClient.setQueryData(workoutQuery(workout.id).queryKey, saved);
		setDraft(toDraft(saved));
		setDirty(false);
	};
	const refreshLists = () => Promise.all(["workouts", "student", "exercises"].map((name) => queryClient.invalidateQueries({ queryKey: ["admin", name] })));
	const save = useMutation({ mutationFn: store, onSuccess: refreshLists });
	const publish = useMutation({
		mutationFn: async (action: "send" | "unsend") => {
			if (dirty) await store();
			const done = await (action === "send" ? sendWorkout(workout.id) : unsendWorkout(workout.id));
			queryClient.setQueryData(workoutQuery(workout.id).queryKey, (now?: Workout) => now && { ...now, sent: action === "send" });
			return done;
		},
		onSettled: () => setAsking(null),
		onSuccess: refreshLists,
	});
	const busy = save.isPending || publish.isPending;
	const error = save.error ?? publish.error;
	const byId = useMemo(() => new Map((exercises.data ?? []).map((one) => [one.id, one])), [exercises.data]);
	const options = useMemo(() => (exercises.data ?? []).filter((one) => one.active).map((one) => ({ id: String(one.id), label: one.name, image: exerciseImage(one) ?? "" })), [exercises.data]);

	return (
		<div className="flex flex-col gap-4">
			<PageHeader
				title={workout.person_name}
				description={draft.title}
				backHref={`/plans/student/${workout.person_id}`}
				meta={<StatusChip size="sm" tone={workout.sent ? "success" : "warning"} label={workout.sent ? t.workouts.sent : t.workouts.draft} />}
				actions={
					<div className="flex flex-wrap gap-2">
						<Button size="sm" variant="secondary" isDisabled={dirty || draft.items.length === 0} onPress={() => window.open(`/api/admin/workouts/${workout.id}/pdf`, "_blank", "noopener")}>{b.pdf}</Button>
						{workout.sent ? <Button size="sm" variant="danger-soft" isDisabled={busy} onPress={() => setAsking("unsend")}>{b.unsend}</Button> : null}
					</div>
				}
			/>
			{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
			{publish.isSuccess && !dirty ? <Notice tone="success" role="status">{publish.data.message}</Notice> : workout.sent ? <Notice tone="info">{b.live}</Notice> : null}

			<SectionCard title={b.info}>
				<div className="grid grid-cols-1 gap-4 md:grid-cols-3">
					<TextField label={t.workouts.titleField} value={draft.title} onChange={(title) => change({ title })} maxLength={150} isRequired />
					<DateField label={t.workouts.date} value={draft.date} onChange={(date) => change({ date: date || draft.date })} />
					<TextField label={b.rest} description={b.restHint} value={draft.rest} onChange={(rest) => change({ rest })} maxLength={60} />
				</div>
			</SectionCard>

			{SECTIONS.map((section) => (
				<SectionEditor key={section} section={section} items={draft.items} options={options} byId={byId} records={records} onRecord={setRecording} onItems={changeItems} />
			))}

			<TextAreaField label={b.note} value={draft.note} onChange={(note) => change({ note })} rows={3} maxLength={3000} />

			<SectionCard title={b.done}>
				{workout.days.length === 0 ? <p className="text-sm text-muted">{b.doneNone}</p> : (
					<ul className="flex flex-col gap-2">
						{workout.days.slice(0, 14).map((day) => (
							<li key={day.iso} className="flex justify-between gap-3 text-sm">
								<span className="tabular-nums">{day.date}</span>
								<span className="text-muted">{fill(b.doneLine, { n: formatNumber(day.done.length), total: formatNumber(workout.item_list.length) })}</span>
							</li>
						))}
					</ul>
				)}
			</SectionCard>

			<DecisionBar label={b.save} summary={dirty ? b.unsaved : fill(b.count, { n: formatNumber(draft.items.length) })}>
				<DecisionBar.Action label={b.save} tone="secondary" isDisabled={!dirty || !draft.title.trim() || busy} isPending={save.isPending} onPress={() => save.mutate()} />
				<DecisionBar.Action label={workout.sent ? b.resend : b.send} isDisabled={draft.items.length === 0 || !draft.title.trim() || busy} isPending={publish.isPending} onPress={() => setAsking("send")} />
			</DecisionBar>

			{recording ? <RecordDialog exercise={recording} save={async (body) => { await addRecord(workout.person_id, body); await queryClient.invalidateQueries({ queryKey: recordsQuery(workout.person_id).queryKey }); }} onClose={() => setRecording(null)} /> : null}
			<ConfirmDialog isOpen={asking === "send"} onOpenChange={(isOpen) => !isOpen && setAsking(null)} title={fill(b.sendTitle, { name: workout.person_name })} description={b.sendBody} confirmLabel={b.sendGo} isPending={publish.isPending} onConfirm={() => publish.mutate("send")} />
			<ConfirmDialog isOpen={asking === "unsend"} onOpenChange={(isOpen) => !isOpen && setAsking(null)} tone="danger" title={b.unsend} description={b.unsendBody} confirmLabel={b.unsend} isPending={publish.isPending} onConfirm={() => publish.mutate("unsend")} />
			<ConfirmDialog isOpen={blocker.status === "blocked"} onOpenChange={(isOpen) => !isOpen && blocker.reset?.()} tone="danger" title={b.leaveTitle} description={b.leaveBody} confirmLabel={b.leaveGo} onConfirm={() => blocker.proceed?.()} />
		</div>
	);
}

type SectionProps = {
	section: Section;
	items: DraftItem[];
	options: ExerciseOption[];
	byId: Parameters<typeof ItemEditor>[0]["byId"];
	records: Parameters<typeof ItemEditor>[0]["records"];
	onRecord: (exercise: Exercise) => void;
	onItems: (update: (items: DraftItem[]) => DraftItem[]) => void;
};

function SectionEditor({ section, items, options, byId, records, onRecord, onItems }: SectionProps) {
	const mine = items.filter((item) => item.section === section);
	const [groups, setGroups] = useState<Groups>(ALL_GROUPS);
	const offered = useMemo(() => options.filter((one) => { const row = byId.get(Number(one.id)); return row !== undefined && inGroups(row, groups); }), [options, byId, groups]);
	return (
		<section className="flex flex-col gap-3" aria-labelledby={`section-${section}`}>
			<div className="flex items-center gap-2">
				<h2 id={`section-${section}`} className="text-lg font-semibold">{b.sections[section]}</h2>
				{mine.length > 0 ? <StatusChip size="sm" tone="neutral" label={fill(b.count, { n: formatNumber(mine.length) })} /> : null}
			</div>
			{mine.length > 0 ? (
				<ol className="flex flex-col gap-3">
					{mine.map((item, index) => (
						<ItemEditor
							key={item.key}
							item={item}
							number={index + 1}
							isFirst={index === 0}
							isLast={index === mine.length - 1}
							exercises={options}
							byId={byId}
							records={records}
							onRecord={onRecord}
							onChange={(changed) => onItems((all) => all.map((one) => (one.key === item.key ? changed : one)))}
							onMove={(step) => onItems((all) => moveItem(all, item.key, step))}
							onCopy={() => onItems((all) => all.flatMap((one) => (one.key === item.key ? [one, copyItem(one)] : [one])))}
							onRemove={() => onItems((all) => all.filter((one) => one.key !== item.key))}
						/>
					))}
				</ol>
			) : (
				<p className="text-sm text-muted">{b.empty}</p>
			)}
			<div className="flex flex-wrap items-end gap-3">
				<GroupSelects value={groups} onChange={setGroups} />
				<div className="w-full md:w-96">
					<SearchPicker label={b.add[section]} placeholder={b.addHint} description={groups === ALL_GROUPS ? undefined : fill(b.offered, { n: formatNumber(offered.length) })} items={offered} onPick={(row) => onItems((all) => [...all, newItem(section, byId.get(Number(row.id)) ?? null, all)])} />
				</div>
				{section === "CARDIO" ? <Button variant="secondary" onPress={() => onItems((all) => [...all, newItem(section, null, all)])}>{b.freeCardio}</Button> : null}
			</div>
		</section>
	);
}
