import { KeyValueList, SectionCard, StatusChip } from "@nyxon/nasim";
import { useState } from "react";
import { formatNumber } from "@/shared/format";
import { t } from "@/strings";
import type { NutritionPlan } from "./api";
import { MacroBoard } from "./MacroBoard";
import { type Item, todayIndex, type Week } from "./week";
import { WeekBars } from "./WeekBars";

const n = t.nutrition;
const amount = new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 2 });

/** The plan as its student sees it; the coach's preview is this same view. */
export function PlanView({ plan }: { plan: NutritionPlan }) {
	return (
		<div className="flex flex-col gap-4">
			{plan.week ? <WeekView week={plan.week} plan={plan} /> : null}
			{plan.note ? <SectionCard title={n.coachNote}><p className="whitespace-pre-line leading-7">{plan.note}</p></SectionCard> : null}
			<SectionCard title={n.result} description={n.boardHint}>
				<MacroBoard result={plan.result} />
			</SectionCard>
			<SectionCard title={n.basis} description={n.basisHint}>
				<KeyValueList
					layout="grid"
					items={[
						{ label: t.body.age, value: formatNumber(plan.age), numeric: true },
						{ label: n.height, value: formatNumber(plan.height_cm), numeric: true },
						{ label: n.weight, value: formatNumber(plan.weight), numeric: true },
						{ label: n.bmrLabel, value: formatNumber(plan.result.training.bmr), numeric: true },
					]}
				/>
			</SectionCard>
		</div>
	);
}

function WeekView({ week, plan }: { week: Week; plan: NutritionPlan }) {
	const today = todayIndex();
	const [index, setIndex] = useState(today);
	const day = week.days[index]!;
	return (
		<SectionCard title={n.week.title} description={n.week.pickDay}>
			<div className="flex flex-col gap-4">
				<WeekBars week={week} result={plan.result} day={index} onDay={setIndex} />
				<div className="flex flex-col gap-4" aria-live="polite">
					<div className="flex flex-wrap items-center gap-2">
						<h3 className="text-xl font-black">{n.week.days[index]}</h3>
						{index === today ? <StatusChip size="sm" tone="success" label={n.week.today} /> : null}
						{plan.result.rest ? <StatusChip size="sm" tone="neutral" label={day.rest ? n.rest : n.training} /> : null}
					</div>
					<ol className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
						{week.meals.map((meal, m) => (
							// biome-ignore lint/suspicious/noArrayIndexKey: two meals may share a name
							<li key={m} className="flex flex-col gap-3 rounded-2xl border border-border bg-surface p-4">
								<div className="flex items-baseline justify-between gap-2">
									<h4 className="font-bold">{meal.title}</h4>
									{meal.time ? <span className="text-xs text-muted">{meal.time}</span> : null}
								</div>
								{day.meals[m]!.length === 0 ? <p className="text-sm text-muted">{n.week.nothing}</p> : (
									<ul className="flex flex-col">
										{/* biome-ignore lint/suspicious/noArrayIndexKey: a line has no identity of its own */}
										{day.meals[m]!.map((item, k) => <Line key={k} item={item} />)}
									</ul>
								)}
							</li>
						))}
					</ol>
				</div>
			</div>
		</SectionCard>
	);
}

function Line({ item }: { item: Item }) {
	return (
		<li className="flex items-baseline justify-between gap-3 border-t border-separator py-2 text-sm first:border-t-0">
			<bdi>{item.name}</bdi>
			{item.amount ? <span className="shrink-0 font-semibold tabular-nums">{amount.format(item.amount)} {item.unit}</span> : null}
		</li>
	);
}
