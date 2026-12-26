import { Button, NumberField, StatusChip } from "@nyxon/nasim";
import { useState } from "react";
import { tv } from "tailwind-variants";
import CheckIcon from "~icons/solar/check-read-linear";
import type { Exercise, WorkoutItem } from "@/features/workouts/api";
import { exerciseThumb } from "@/features/workouts/api";
import { ExercisePicture } from "@/features/workouts/ExercisePicture";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { Last, Slot } from "./api";
import { prefill, setText } from "./figures";
import type { Op, Shown } from "./queue";

const r = t.training;
const MOST_SETS = 20;
const card = tv({ base: "flex flex-col gap-4 rounded-2xl border p-4 transition-colors", variants: { done: { true: "border-accent bg-accent/10", false: "border-border bg-surface" } } });
const check = tv({
	base: "flex size-12 shrink-0 cursor-pointer items-center justify-center rounded-full border-2 outline-none transition-colors focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-background disabled:cursor-not-allowed disabled:opacity-50",
	variants: { done: { true: "border-accent bg-accent text-accent-foreground", false: "border-accent text-accent hover:bg-accent/10" } },
});

type Props = {
	item: WorkoutItem;
	slots: Slot[];
	last: Record<string, Last>;
	shown: Shown[];
	done: boolean;
	onLog: (op: Op, rest: number | null) => void;
	onTick: (done: boolean) => void;
	onAsk?: (name: string) => void;
	onZoom: (exercise: Exercise) => void;
};

/** One exercise while training: a line per set, filled in already, one press to log it. */
export function LiveItem({ item, slots, last, shown, done, onLog, onTick, onAsk, onZoom }: Props) {
	const moves = [item.exercise, item.pair].filter((one): one is Exercise => one !== null);
	const mine = shown.filter((set) => set.item === item.id);
	const [extra, setExtra] = useState(0);
	const count = Math.min(MOST_SETS, Math.max(slots.length, ...mine.map((set) => set.no)) + extra);
	if (moves.length === 0 || count === 0) {
		const name = moves.map((one) => one.name).join(" + ") || (item.name ?? "");
		const amount = [item.amount, item.pair_amount].filter(Boolean).join(" + ");
		return (
			<li className={card({ done })}>
				<div className="flex items-center gap-3">
					<button type="button" role="checkbox" aria-checked={done} aria-label={fill(t.workouts.view.tick, { name })} className={check({ done })} onClick={() => onTick(!done)}><CheckIcon className="size-6" aria-hidden /></button>
					<span className="flex min-w-0 flex-col"><span className="font-semibold" dir="auto">{name}</span>{amount ? <bdi className="text-sm text-muted">{amount}</bdi> : null}</span>
				</div>
				{item.note ? <p className="whitespace-pre-line text-sm text-muted">{item.note}</p> : null}
			</li>
		);
	}
	return (
		<li className={card({ done })}>
			{moves.map((move, side) => {
				const before = last[move.id];
				const first = slots[0];
				const plan = [first?.reps && fill(r.planReps, { reps: first.reps }), first?.weight].filter(Boolean).join(" · ");
				return (
					<section key={move.id} className="flex flex-col gap-3">
						<div className="flex items-start gap-3">
							{move.image ? <button type="button" aria-label={fill(t.workouts.view.zoom, { name: move.name })} className="shrink-0 cursor-zoom-in rounded-field outline-none focus-visible:ring-2 focus-visible:ring-accent" onClick={() => onZoom(move)}><ExercisePicture exercise={move} src={exerciseThumb(move)} /></button> : null}
							<div className="flex min-w-0 flex-1 flex-col gap-1">
								<h3 className="font-semibold" dir="auto">{move.name}</h3>
								{plan ? <p className="text-sm text-muted">{fill(r.plan, { text: plan })}</p> : null}
								{before ? <p className="text-sm text-muted">{fill(r.last, { date: before.date, sets: before.sets.map(setText).join("، ") })}</p> : null}
							</div>
							{done && side === 0 ? <StatusChip size="sm" tone="success" label={r.done} /> : null}
						</div>
						<ol className="flex flex-col gap-2">
							{Array.from({ length: count }, (_, index) => index + 1).map((no) => (
								<SetLine
									key={no}
									no={no}
									name={move.name}
									start={prefill(slots[no - 1] ?? slots.at(-1), before, no, side as 0 | 1)}
									logged={mine.find((set) => set.exercise === move.id && set.no === no)}
									onLog={(value) => onLog({ item: item.id, exercise: move.id, no, value }, value ? ((slots[no - 1] ?? slots.at(-1))?.rest ?? null) : null)}
								/>
							))}
						</ol>
					</section>
				);
			})}
			<div className="flex flex-wrap gap-2">
				{count < MOST_SETS ? <Button size="sm" variant="secondary" onPress={() => setExtra((n) => n + 1)}>{r.addSet}</Button> : null}
				{onAsk ? <Button size="sm" variant="ghost" onPress={() => onAsk(moves.map((one) => one.name).join(" + "))}>{r.askCoach}</Button> : null}
			</div>
			{item.note ? <p className="whitespace-pre-line text-sm text-muted">{item.note}</p> : null}
		</li>
	);
}

type LineProps = { no: number; name: string; start: { reps: number | null; weight: number | null }; logged?: Shown; onLog: (value: Op["value"]) => void };

function SetLine({ no, name, start, logged, onLog }: LineProps) {
	const [typed, setTyped] = useState<{ reps?: number | null; weight?: number | null }>({});
	const weight = "weight" in typed ? typed.weight : (logged ? logged.weight : start.weight);
	const reps = "reps" in typed ? typed.reps : (logged ? logged.reps : start.reps);
	const isSame = logged !== undefined && (logged.weight ?? null) === (weight || null) && logged.reps === reps;
	const words = { n: formatNumber(no), name };
	const isGood = reps != null && reps >= 1 && reps <= 500 && Number.isInteger(reps) && (weight ?? 0) <= 1000;
	const press = () => {
		onLog(isSame ? null : { reps: reps ?? 0, weight: weight || null });
		setTyped(isSame ? { reps, weight } : {}); // taken back: the figures stay to be pressed again
	};
	const field = no > 1 ? "[&_label]:sr-only" : undefined; // the first line names the columns
	return (
		<li className="grid grid-cols-[3.25rem_1fr_1fr_auto] items-end gap-x-2">
			{logged?.record ? <span className="col-span-4 pb-1"><StatusChip size="sm" tone="success" label={r.record} /></span> : null}
			<span className="flex h-11 items-center text-sm font-medium">{fill(r.set, words)}</span>
			<NumberField className={field} label={<><span aria-hidden>{r.kg}</span><span className="sr-only">{fill(r.kgOf, words)}</span></>} value={weight ?? undefined} onChange={(next) => setTyped((now) => ({ ...now, weight: next ?? null }))} minValue={0} formatOptions={{ maximumFractionDigits: 2 }} hideSteppers reportWhileTyping />
			<NumberField className={field} label={<><span aria-hidden>{r.reps}</span><span className="sr-only">{fill(r.repsOf, words)}</span></>} value={reps ?? undefined} onChange={(next) => setTyped((now) => ({ ...now, reps: next ?? null }))} minValue={0} formatOptions={{ maximumFractionDigits: 0 }} hideSteppers reportWhileTyping />
			<button type="button" aria-pressed={isSame} disabled={!isGood} aria-label={fill(isSame ? r.undo : r.save, words)} className={check({ done: isSame })} onClick={press}><CheckIcon className="size-6" aria-hidden /></button>
		</li>
	);
}
