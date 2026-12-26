import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Button, EmptyState, UsageBar } from "@nyxon/nasim";
import TrashIcon from "~icons/solar/trash-bin-minimalistic-linear";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { type Day, removeMeal, studentStateQuery } from "./api";

const a = t.assistant;

/** What the student ate today, against the plan the coach sent. */
export function DayPane({ day }: { day: Day }) {
	const queryClient = useQueryClient();
	const remove = useMutation({
		mutationFn: removeMeal,
		onSuccess: (left) => queryClient.setQueryData(studentStateQuery.queryKey, (state) => state && { ...state, day: left }),
	});
	const { total, target, meals } = day;
	const macros = (of: Record<"protein" | "carbs" | "fat", number>) => fill(a.macros, { protein: formatNumber(of.protein), carbs: formatNumber(of.carbs), fat: formatNumber(of.fat) });
	return (
		<div className="flex flex-col gap-4 p-4">
			<h2 className="font-semibold">{a.day}</h2>
			{target ? <UsageBar label={a.eaten} used={total.kcal} total={target.kcal} valueText={fill(a.kcalOf, { used: formatNumber(total.kcal), total: formatNumber(target.kcal) })} /> : (
				<p className="flex items-baseline justify-between gap-2"><span className="text-sm text-muted">{a.eaten}</span><span className="text-lg font-semibold tabular-nums">{fill(a.kcal, { n: formatNumber(total.kcal) })}</span></p>
			)}
			{meals.length ? (
				<>
					<p className="text-sm text-muted tabular-nums">{macros(total)}</p>
					<ul className="flex flex-col divide-y divide-separator">
						{meals.map((meal) => (
							<li key={meal.id} className="flex items-center justify-between gap-2 py-2">
								<span className="flex min-w-0 flex-col">
									<span className="truncate font-medium">{meal.title}</span>
									<span className="text-sm text-muted tabular-nums">{fill(a.kcal, { n: formatNumber(meal.kcal) })}</span>
								</span>
								<Button isIconOnly variant="ghost" className="size-11 shrink-0" aria-label={fill(a.removeMeal, { title: meal.title })} isPending={remove.isPending && remove.variables === meal.id} onPress={() => remove.mutate(meal.id)}><TrashIcon /></Button>
							</li>
						))}
					</ul>
					<p className="text-xs text-muted">{a.estimate}</p>
				</>
			) : <EmptyState title={a.noMeals} description={a.noMealsHint} />}
		</div>
	);
}
