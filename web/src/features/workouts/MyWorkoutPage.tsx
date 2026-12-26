import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ErrorState, ImageViewer, LinkButton, Notice, PageHeader, PageSkeleton, SectionCard, UsageBar } from "@nyxon/nasim";
import { useState } from "react";
import { openTrainingQuery } from "@/features/training/api";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { addMyRecord, exerciseImage, myWorkoutQuery, SECTIONS, tickItem, type Exercise, type Workout } from "./api";
import { RecordDialog } from "./RecordDialog";
import { Item } from "./WorkoutItemCard";

const v = t.workouts.view;
const b = t.workouts.build;
/** The student's program for the gym floor: pictures, figures, and a tick per exercise, per day. */
export function MyWorkoutPage({ id }: { id: number }) {
	const queryClient = useQueryClient();
	const query = useQuery(myWorkoutQuery(id));
	const isTraining = useQuery(openTrainingQuery).data?.workout_id === id;
	const [zoomed, setZoomed] = useState<Exercise | null>(null);
	const [recording, setRecording] = useState<Exercise | null>(null);
	const key = myWorkoutQuery(id).queryKey;
	const tick = useMutation({
		mutationFn: ({ item, done }: { item: number; done: boolean }) => tickItem(id, item, done),
		scope: { id: `tick-${id}` }, // one at a time: answers can never arrive out of order
		onMutate: async ({ item, done }) => {
			await queryClient.cancelQueries({ queryKey: key });
			queryClient.setQueryData(key, (now?: Workout) => now && withTick(now, item, done));
		},
		onError: () => queryClient.invalidateQueries({ queryKey: key }),
		onSettled: () => {
			// The last of a run of taps settles the truth.
			if (queryClient.isMutating() === 1) void queryClient.invalidateQueries({ queryKey: key });
		},
	});
	if (query.isPending) return <PageSkeleton />;
	if (query.isError) return <ErrorState as="h1" onRetry={() => void query.refetch()} />;
	const workout = query.data;
	const done = new Set(workout.days.find((day) => day.iso === workout.today)?.done);
	const total = workout.item_list.length;
	const past = workout.days.filter((day) => day.iso !== workout.today);
	const picture = zoomed ? exerciseImage(zoomed) : null;

	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={workout.title} description={workout.date} backHref="/programs" actions={<Button size="sm" variant="secondary" onPress={() => window.open(`/api/me/workouts/${id}/pdf`, "_blank", "noopener")}>{v.pdf}</Button>} />
			<div className="sticky top-(--nasim-header-height,0px) z-10 -mx-4 border-b border-border bg-background px-4 py-3 sm:mx-0 sm:rounded-2xl sm:border sm:bg-surface">
				<UsageBar warningAt={101} dangerAt={101} label={v.today} used={done.size} total={total} valueText={done.size === total && total > 0 ? v.allDone : fill(v.progress, { n: formatNumber(done.size), total: formatNumber(total) })} />
			</div>
			<div className="flex flex-col gap-3 rounded-2xl border border-accent bg-accent/10 p-4 sm:flex-row sm:items-center sm:justify-between">
				<p className="text-sm">{t.training.startHint}</p>
				<LinkButton href={`/live/${id}`}>{isTraining ? t.training.resume : t.training.start}</LinkButton>
			</div>
			{tick.isError ? <Notice tone="danger" role="alert">{v.failed}</Notice> : null}
			{SECTIONS.map((section) => {
				const items = workout.item_list.filter((item) => item.section === section);
				return items.length === 0 ? null : (
					<section key={section} className="flex flex-col gap-3">
						<h2 className="text-lg font-semibold">{b.sections[section]}</h2>
						<ol className="grid grid-cols-1 gap-3 xl:grid-cols-2">
							{items.map((item) => <Item key={item.id} item={item} picture={exerciseImage} done={done.has(item.id)} onTick={(next) => tick.mutate({ item: item.id, done: next })} onZoom={setZoomed} onRecord={setRecording} />)}
						</ol>
					</section>
				);
			})}
			{workout.rest_between ? <p className="text-sm"><span className="text-muted">{v.rest}: </span><bdi>{workout.rest_between}</bdi></p> : null}
			{workout.note ? <SectionCard title={v.coachNote}><p className="whitespace-pre-line">{workout.note}</p></SectionCard> : null}
			{past.length > 0 ? (
				<SectionCard title={v.history}>
					<ul className="flex flex-col gap-2">
						{past.slice(0, 14).map((day) => (
							<li key={day.iso} className="flex justify-between gap-3 text-sm">
								<span className="tabular-nums">{day.date}</span>
								<span className="text-muted">{fill(b.doneLine, { n: formatNumber(day.done.length), total: formatNumber(total) })}</span>
							</li>
						))}
					</ul>
				</SectionCard>
			) : null}
			{recording ? (
				<RecordDialog
					exercise={recording}
					save={async (body) => {
						await addMyRecord(body);
						await queryClient.invalidateQueries({ queryKey: ["me"] });
					}}
					onClose={() => setRecording(null)}
				/>
			) : null}
			{zoomed && picture ? <ImageViewer isOpen onOpenChange={(isOpen) => !isOpen && setZoomed(null)} src={picture} title={zoomed.name} /> : null}
		</div>
	);
}

function withTick(workout: Workout, item: number, done: boolean): Workout {
	const today = workout.days.find((day) => day.iso === workout.today) ?? { iso: workout.today, date: "", done: [] };
	const ids = done ? [...new Set([...today.done, item])] : today.done.filter((id) => id !== item);
	return { ...workout, days: [{ ...today, done: ids }, ...workout.days.filter((day) => day.iso !== workout.today)] };
}
