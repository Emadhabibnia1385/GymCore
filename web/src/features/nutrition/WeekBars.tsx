import { tv } from "tailwind-variants";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { Result, Target } from "./api";
import { MACROS, slices } from "./macros";
import { daySums, type DayMeals, type Week } from "./week";

const w = t.nutrition.week;
const bar = tv({ base: "block w-full transition-[height] duration-500 ease-out motion-reduce:transition-none", variants: { macro: { protein: "bg-protein", carbs: "bg-carbs", fat: "bg-fat" } } });
const column = tv({
	base: "flex min-w-0 flex-1 cursor-pointer flex-col items-center gap-2 rounded-xl px-0.5 pb-2 pt-3 outline-none transition-colors focus-visible:ring-2 focus-visible:ring-accent sm:px-2",
	variants: { on: { true: "bg-surface-secondary font-bold", false: "text-muted hover:bg-surface-secondary/50" } },
});

export const targetOf = (day: DayMeals, result: Result): Target => (day.rest && result.rest) || result.training;

/** The week's calories, one bar a day against that day's target; tapping a bar opens the day. */
export function WeekBars({ week, result, day, onDay }: { week: Week; result: Result; day: number; onDay: (day: number) => void }) {
	const sums = week.days.map(daySums);
	const tallest = Math.max(...sums.map((one) => one.kcal), ...week.days.map((one) => targetOf(one, result).calories), 1);
	return (
		<fieldset>
			<legend className="sr-only">{w.pickDay}</legend>
			<div className="flex gap-1">
				{sums.map((one, index) => {
					const target = targetOf(week.days[index]!, result).calories;
					const name = w.days[index]!;
					return (
						<button key={name} type="button" aria-pressed={index === day} className={column({ on: index === day })} onClick={() => onDay(index)}>
							<span aria-hidden className="relative flex h-28 w-full items-end justify-center">
								<span className="flex w-5 flex-col-reverse gap-px overflow-hidden rounded-t-md sm:w-9">
									{slices({ bmr: 0, calories: one.kcal, protein: one.protein, carbs: one.carbs, fat: one.fat }).map((piece) => <span key={piece.macro} className={bar({ macro: piece.macro })} style={{ height: `${(one.kcal / tallest) * piece.size * 1.12}px` }} />)}
								</span>
								<span className="absolute inset-x-1 border-t-2 border-dashed border-foreground/50" style={{ bottom: `${(target / tallest) * 112 - 2}px` }} />
							</span>
							<span className="w-full truncate text-xs sm:text-sm" aria-hidden><span className="sm:hidden">{w.shortDays[index]}</span><span className="hidden sm:inline">{name}</span></span>
							<span className="sr-only">{fill(w.dayTotal, { day: name, kcal: formatNumber(Math.round(one.kcal)), target: formatNumber(target) })}</span>
						</button>
					);
				})}
			</div>
			<p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
				{MACROS.map((macro) => <span key={macro} className="flex items-center gap-1.5"><span aria-hidden className={`${bar({ macro })} !size-2.5 rounded-sm`} />{t.nutrition.names[macro]}</span>)}
				<span className="flex items-center gap-1.5"><span aria-hidden className="w-4 border-t-2 border-dashed border-foreground/50" />{w.target}</span>
			</p>
		</fieldset>
	);
}
