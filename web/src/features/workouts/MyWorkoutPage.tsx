import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ErrorState, ImageViewer, Notice, PageHeader, PageSkeleton, SectionCard, UsageBar } from "@nyxon/nasim";
import { useState } from "react";
import { tv } from "tailwind-variants";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { addMyRecord, exerciseImage, myWorkoutQuery, SECTIONS, SET_FIELDS, tickItem, type Exercise, type Workout, type WorkoutItem } from "./api";
import { itemName } from "./draft";
import { ExercisePicture } from "./ExercisePicture";
import { RecordDialog } from "./RecordDialog";
import { VideoLink } from "./VideoLink";

const v = t.workouts.view;
const b = t.workouts.build;
const LABEL = { sets: b.sets, reps: b.reps, intensity: b.intensity, weight: b.weight, tempo: b.tempo, rest: b.restSet };
const card = tv({ base: "flex flex-col gap-3 rounded-2xl border p-4 transition-colors", variants: { done: { true: "border-accent bg-accent/10", false: "border-border bg-surface" } } });
const check = tv({
	base: "flex size-11 shrink-0 cursor-pointer items-center justify-center rounded-full border-2 text-lg font-bold outline-none transition-colors focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-background",
	variants: { done: { true: "border-accent bg-accent text-accent-foreground", false: "border-border text-transparent hover:border-accent" } },
});

/** The student's program for the gym floor: pictures, figures, and a tick per exercise, per day. */
export function MyWorkoutPage({ id }: { id: number }) {
	const queryClient = useQueryClient();
	const query = useQuery(myWorkoutQuery(id));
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
			<div className="sticky top-0 z-10 -mx-4 border-b border-border bg-background px-4 py-3 sm:mx-0 sm:rounded-2xl sm:border sm:bg-surface">
				<UsageBar warningAt={101} dangerAt={101} label={v.today} used={done.size} total={total} valueText={done.size === total && total > 0 ? v.allDone : fill(v.progress, { n: formatNumber(done.size), total: formatNumber(total) })} />
			</div>
			{tick.isError ? <Notice tone="danger" role="alert">{v.failed}</Notice> : null}
			{SECTIONS.map((section) => {
				const items = workout.item_list.filter((item) => item.section === section);
				return items.length === 0 ? null : (
					<section key={section} className="flex flex-col gap-3">
						<h2 className="text-lg font-semibold">{b.sections[section]}</h2>
						<ol className="grid grid-cols-1 gap-3 xl:grid-cols-2">
							{items.map((item) => <Item key={item.id} item={item} done={done.has(item.id)} onTick={(next) => tick.mutate({ item: item.id, done: next })} onZoom={setZoomed} onRecord={setRecording} />)}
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

function Item({ item, done, onTick, onZoom, onRecord }: { item: WorkoutItem; done: boolean; onTick: (done: boolean) => void; onZoom: (exercise: Exercise) => void; onRecord: (exercise: Exercise) => void }) {
	const name = itemName(item);
	const movements = [item.exercise?.name ?? item.name, item.pair?.name].filter((one): one is string => Boolean(one));
	const pictures = [item.exercise, item.pair].filter((one): one is Exercise => Boolean(one?.image));
	const minutes = [item.amount, item.pair_amount].filter(Boolean).join(" + ");
	const facts = [minutes && { label: b.minutes, value: minutes }, item.speed && { label: b.speed, value: item.speed }, item.one_rm && { label: b.oneRm, value: item.one_rm }].filter((fact) => Boolean(fact)) as { label: string; value: string }[];
	const columns = SET_FIELDS.filter((field) => item.sets.some((line) => line[field]));
	return (
		<li className={card({ done })}>
			<div className="flex items-center gap-3">
				<button type="button" role="checkbox" aria-checked={done} aria-label={fill(v.tick, { name })} className={check({ done })} onClick={() => onTick(!done)}><span aria-hidden>✓</span></button>
				<h3 className="flex min-w-0 flex-1 flex-col items-start" dir="auto">
					{movements.map((one, index) => (
						<span key={one} className="flex max-w-full items-center gap-2">{index > 0 ? <span className="text-muted">+</span> : null}<VideoLink name={one} /></span>
					))}
				</h3>
			</div>
			{pictures.length > 0 ? (
				<div className={pictures.length > 1 ? "grid grid-cols-2 gap-2" : undefined}>
					{pictures.map((one) => (
						<button key={one.id} type="button" aria-label={fill(v.zoom, { name: one.name })} className="block w-full cursor-zoom-in rounded-field outline-none focus-visible:ring-2 focus-visible:ring-accent" onClick={() => onZoom(one)}>
							<ExercisePicture exercise={one} size="lg" />
						</button>
					))}
				</div>
			) : null}
			{item.sets.length > 0 ? (
				<table className="w-full text-center text-sm">
					<thead><tr>{columns.map((field) => <th key={field} scope="col" className="pb-1 text-xs font-medium text-muted">{LABEL[field]}</th>)}</tr></thead>
					<tbody>
						{item.sets.map((line, index) => (
							// biome-ignore lint/suspicious/noArrayIndexKey: a line has no identity of its own
							<tr key={index} className="border-t border-separator">{columns.map((field) => <td key={field} className="py-2 font-medium tabular-nums"><bdi>{line[field] ?? "—"}</bdi></td>)}</tr>
						))}
					</tbody>
				</table>
			) : null}
			{facts.length > 0 ? <dl className="flex flex-wrap gap-x-6 gap-y-1 text-sm">{facts.map((fact) => <div key={fact.label} className="flex gap-1"><dt className="text-muted">{fact.label}:</dt><dd className="font-medium"><bdi>{fact.value}</bdi></dd></div>)}</dl> : null}
			{item.sets.length > 0 ? (
				<div className="flex flex-wrap gap-2">
					{[item.exercise, item.pair].filter((one): one is Exercise => one !== null).map((one) => (
						<Button key={one.id} size="sm" variant="ghost" aria-label={fill(t.workouts.record.title, { name: one.name })} onPress={() => onRecord(one)}>
							{item.pair ? fill(t.workouts.record.addNamed, { name: one.name }) : t.workouts.record.add}
						</Button>
					))}
				</div>
			) : null}
			{item.note ? <p className="whitespace-pre-line text-sm text-muted">{item.note}</p> : null}
		</li>
	);
}
