import { Button, NumberField, RowActions, SearchPicker, SectionCard, SelectField, TextField } from "@nyxon/nasim";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { describeFood, findFoods } from "./foodText";
import { type Food, freeItem, fromFood, GRAM, inUnit, type Item, itemSums, type Meal } from "./week";

const w = t.nutrition.week;

type Props = {
	meal: Meal;
	items: Item[];
	foods: Map<string, Food>;
	onItems: (items: Item[]) => void;
	onNewFood: () => void;
};

/** One meal of one day: foods from the bank with their amounts, or plain words. */
export function MealEditor({ meal, items, foods, onItems, onNewFood }: Props) {
	const kcal = items.reduce((sum, item) => sum + itemSums(item).kcal, 0);
	const put = (index: number, item: Item) => onItems(items.map((one, n) => (n === index ? item : one)));
	const move = (index: number, step: number) => {
		const next = [...items];
		next.splice(index + step, 0, ...next.splice(index, 1));
		onItems(next);
	};
	return (
		<SectionCard title={meal.title || w.mealUnnamed} description={meal.time ?? undefined} actions={<span className="text-sm text-muted tabular-nums">{fill(w.kcal, { n: formatNumber(Math.round(kcal)) })}</span>}>
			<div className="flex flex-col gap-4">
				{items.length > 0 ? (
					<ul className="flex flex-col gap-3">
						{items.map((item, index) => (
							<ItemRow
								// biome-ignore lint/suspicious/noArrayIndexKey: a line has no identity of its own
								key={index}
								item={item}
								food={foods.get(item.name)}
								isFirst={index === 0}
								isLast={index === items.length - 1}
								onChange={(changed) => put(index, changed)}
								onMove={(step) => move(index, step)}
								onRemove={() => onItems(items.filter((_, n) => n !== index))}
							/>
						))}
					</ul>
				) : <p className="text-sm text-muted">{w.emptyMeal}</p>}
				<div className="flex flex-wrap items-end gap-2">
					<div className="w-full md:w-80">
						<SearchPicker label={fill(w.addTo, { meal: meal.title })} placeholder={w.addHint} search={async (text) => findFoods([...foods.values()], text).map((food) => ({ id: String(food.id), label: food.name, description: describeFood(food), food }))} onPick={(row) => onItems([...items, fromFood(row.food)])} />
					</div>
					<Button size="sm" variant="secondary" onPress={() => onItems([...items, freeItem(w.freeMeal)])}>{w.addFree}</Button>
					<Button size="sm" variant="ghost" onPress={onNewFood}>{w.newFood}</Button>
				</div>
			</div>
		</SectionCard>
	);
}

type RowProps = { item: Item; food: Food | undefined; isFirst: boolean; isLast: boolean; onChange: (item: Item) => void; onMove: (step: -1 | 1) => void; onRemove: () => void };

function ItemRow({ item, food, isFirst, isLast, onChange, onMove, onRemove }: RowProps) {
	const free = item.unit === null;
	const units = [...new Set([...(food?.units.map((unit) => unit.name) ?? []), ...(item.unit ? [item.unit] : []), GRAM])];
	return (
		<li className="flex items-end gap-2 rounded-field border border-border p-3">
			<div className="grid min-w-0 flex-1 grid-cols-2 items-end gap-2 sm:grid-cols-[minmax(0,1fr)_5rem_11rem]">
				{free ? <div className="col-span-full"><TextField label={w.words} value={item.name} onChange={(name) => onChange({ ...item, name })} maxLength={200} /></div> : (
					<>
						<div className="col-span-full flex min-w-0 flex-col sm:col-span-1 sm:pb-1">
							<bdi className="font-medium">{item.name}</bdi>
							<span className="text-xs text-muted tabular-nums">{item.kcal === null ? w.noFigures : fill(w.kcal, { n: formatNumber(Math.round(itemSums(item).kcal)) })}</span>
						</div>
						<NumberField label={w.amount} value={item.amount ?? undefined} onChange={(amount) => onChange({ ...item, amount: amount ?? null })} minValue={0} maxValue={5000} formatOptions={{ maximumFractionDigits: 2 }} reportWhileTyping hideSteppers />
						<SelectField label={w.unit} value={item.unit} onChange={(unit) => unit && onChange(inUnit(item, unit, food))} options={units.map((unit) => ({ value: unit, label: unit }))} />
					</>
				)}
			</div>
			<RowActions
				label={fill(t.workouts.actionsOf, { name: item.name })}
				items={[...(isFirst ? [] : [{ id: "up", label: t.workouts.build.up }]), ...(isLast ? [] : [{ id: "down", label: t.workouts.build.down }]), { id: "remove", label: t.common.delete, tone: "danger" as const }]}
				onAction={(id) => (id === "up" ? onMove(-1) : id === "down" ? onMove(1) : onRemove())}
			/>
		</li>
	);
}
