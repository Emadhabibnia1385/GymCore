import { Button } from "@nyxon/nasim";
import { tv } from "tailwind-variants";
import { fill, t } from "@/strings";
import { SET_FIELDS, type Exercise, type WorkoutItem } from "./api";
import { itemName } from "./draft";
import { ExercisePicture } from "./ExercisePicture";
import { VideoLink } from "./VideoLink";

const v = t.workouts.view;
const b = t.workouts.build;
const LABEL = { sets: b.sets, reps: b.reps, intensity: b.intensity, weight: b.weight, tempo: b.tempo, rest: b.restSet };
const card = tv({ base: "flex flex-col gap-3 rounded-2xl border p-4 transition-colors", variants: { done: { true: "border-accent bg-accent/10", false: "border-border bg-surface" } } });
const check = tv({
	base: "flex size-11 shrink-0 cursor-pointer items-center justify-center rounded-full border-2 text-lg font-bold outline-none transition-colors focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-background",
	variants: { done: { true: "border-accent bg-accent text-accent-foreground", false: "border-border text-transparent hover:border-accent" } },
});

type Props = {
	item: WorkoutItem;
	/** Where an exercise's picture is read from: the panel, or the link on the PDF. */
	picture: (exercise: Exercise) => string | null;
	onZoom: (exercise: Exercise) => void;
	done?: boolean;
	/** Without these the card is only read. */
	onTick?: (done: boolean) => void;
	onRecord?: (exercise: Exercise) => void;
};

/** One line of a program as the student sees it. */
export function Item({ item, picture, onZoom, done = false, onTick, onRecord }: Props) {
	const name = itemName(item);
	const movements = [item.exercise?.name ?? item.name, item.pair?.name].filter((one): one is string => Boolean(one));
	const pictures = [item.exercise, item.pair].filter((one): one is Exercise => Boolean(one?.image));
	const minutes = [item.amount, item.pair_amount].filter(Boolean).join(" + ");
	const facts = [minutes && { label: b.minutes, value: minutes }, item.speed && { label: b.speed, value: item.speed }, item.one_rm && { label: b.oneRm, value: item.one_rm }].filter((fact) => Boolean(fact)) as { label: string; value: string }[];
	const columns = SET_FIELDS.filter((field) => item.sets.some((line) => line[field]));
	return (
		<li className={card({ done })}>
			<div className="flex items-center gap-3">
				{onTick ? <button type="button" role="checkbox" aria-checked={done} aria-label={fill(v.tick, { name })} className={check({ done })} onClick={() => onTick(!done)}><span aria-hidden>✓</span></button> : null}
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
							<ExercisePicture exercise={one} size="lg" src={picture(one)} />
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
			{onRecord && item.sets.length > 0 ? (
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
