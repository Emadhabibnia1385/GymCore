import { Link } from "@tanstack/react-router";
import { SectionCard, UsageBar } from "@nyxon/nasim";
import { tv } from "tailwind-variants";
import CheckIcon from "~icons/solar/check-read-linear";
import DumbbellIcon from "~icons/solar/dumbbell-large-linear";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { Home, WeekDay } from "./homeApi";

const h = t.home;
const dot = tv({
	base: "flex size-10 items-center justify-center rounded-full border text-sm font-bold sm:size-12",
	variants: {
		state: { trained: "border-accent bg-accent text-accent-foreground", planned: "border-dashed border-accent text-accent", rest: "border-border text-muted" },
		today: { true: "ring-2 ring-accent/50 ring-offset-2 ring-offset-surface" },
	},
});
const stateOf = (day: WeekDay) => (day.trained ? "trained" : day.planned ? "planned" : "rest");

/** Today's program with its ticks, over the week from شنبه to جمعه. */
export function TrainingCard({ training, week }: Pick<Home, "training" | "week">) {
	const trained = week.filter((day) => day.trained).length;
	const all = training !== null && training.done >= training.total;
	return (
		<SectionCard title={h.training} icon={<DumbbellIcon className="size-5" />} className="h-full">
			<div className="flex h-full flex-col justify-between gap-5">
				{training ? (
					<div className="flex flex-col gap-4 sm:flex-row sm:items-end">
						<div className="flex min-w-0 flex-1 flex-col gap-3">
							<p className="truncate text-xl font-bold">{training.title}</p>
							<UsageBar warningAt={101} dangerAt={101} label={all ? h.finished : h.moves} used={training.done} total={training.total} valueText={fill(h.trainingHint, { done: formatNumber(training.done), total: formatNumber(training.total) })} />
						</div>
						<Link to="/programs/workout/$id" params={{ id: String(training.workout_id) }} className="inline-flex min-h-12 shrink-0 items-center justify-center rounded-field bg-accent px-6 font-bold text-accent-foreground outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-background">
							{all ? h.review : training.done > 0 ? h.resume : h.start}
						</Link>
					</div>
				) : <p className="text-muted">{h.noTraining}</p>}
				<div className="flex flex-col gap-3 border-t border-separator pt-4">
					<p className="flex flex-wrap items-baseline justify-between gap-2">
						<span className="font-semibold">{h.week}</span>
						<span className="text-sm text-muted">{trained ? fill(h.weekText, { n: formatNumber(trained) }) : h.weekEmpty}</span>
					</p>
					<ol className="flex justify-between gap-1">
						{week.map((day) => (
							<li key={day.iso} aria-current={day.today ? "date" : undefined} className="flex flex-col items-center gap-1.5">
								<span aria-hidden className={dot({ state: stateOf(day), today: day.today })}>{day.trained ? <CheckIcon className="size-7" /> : day.weekday.charAt(0)}</span>
								<span aria-hidden className={`hidden text-xs sm:block ${day.today ? "font-bold" : "text-muted"}`}>{day.weekday}</span>
								<span className="sr-only">{`${day.weekday}: ${h[stateOf(day)]}`}</span>
							</li>
						))}
					</ol>
				</div>
			</div>
		</SectionCard>
	);
}
