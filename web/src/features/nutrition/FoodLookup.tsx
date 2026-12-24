import { useMutation } from "@tanstack/react-query";
import { Notice, SearchPicker } from "@nyxon/nasim";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { type FoundFood, foodUnits, lookupFood } from "./api";
import type { Unit } from "./week";

const f = t.nutrition.food;

/** Mankan's library beside the form: picking a food fills its figures and its units. */
export function FoodLookup({ onFood, onUnits }: { onFood: (food: FoundFood) => void; onUnits: (units: Unit[]) => void }) {
	const units = useMutation({ mutationFn: foodUnits, onSuccess: onUnits });
	return (
		<div className="flex flex-col gap-3 rounded-field border border-border p-3">
			<SearchPicker
				label={f.lookup}
				description={f.lookupHint}
				placeholder={t.nutrition.week.addHint}
				search={async (text, signal) => (await lookupFood(text, signal)).map((food) => ({ id: String(food.id), label: food.name, description: food.kcal === null ? undefined : fill(f.kcalPer100, { n: formatNumber(food.kcal) }), food }))}
				onPick={(row) => { onFood(row.food); units.mutate(row.food.id); }}
			/>
			{units.isError ? <Notice tone="danger" role="alert">{units.error.message}</Notice> : null}
		</div>
	);
}
