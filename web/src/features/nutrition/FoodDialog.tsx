import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Button, Modal, Notice, NumberField, RowActions, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { fill, t } from "@/strings";
import { foodsQuery, saveFood } from "./api";
import { FoodLookup } from "./FoodLookup";
import { MACROS } from "./macros";
import type { Food, Unit } from "./week";

const f = t.nutrition.food;
const MAX_UNITS = 8;
type Draft = { name: Unit["name"]; grams: Unit["grams"] | undefined };
type Figure = "kcal" | (typeof MACROS)[number];

/** A new food for the bank, or an old one to put right. */
export function FoodDialog({ food, onSaved, onClose }: { food: Food | null; onSaved?: (food: Food) => void; onClose: () => void }) {
	const queryClient = useQueryClient();
	const [name, setName] = useState(food?.name ?? "");
	const [units, setUnits] = useState<Draft[]>(food?.units ?? []);
	const [figures, setFigures] = useState<Record<Figure, number | null>>({ kcal: food?.kcal ?? null, protein: food?.protein ?? null, carbs: food?.carbs ?? null, fat: food?.fat ?? null });
	const putUnit = (index: number, patch: Partial<Draft>) => setUnits(units.map((one, n) => (n === index ? { ...one, ...patch } : one)));
	const ready = units.map((unit) => ({ name: unit.name.trim(), grams: unit.grams ?? 0 })).filter((unit) => unit.name || unit.grams);
	const save = useMutation({
		mutationFn: () => saveFood(food?.id ?? null, { name: name.trim(), units: ready, ...figures }),
		onSuccess: async (saved) => { await queryClient.invalidateQueries({ queryKey: foodsQuery.queryKey }); onSaved?.(saved); onClose(); },
	});
	const exact = { reportWhileTyping: true, hideSteppers: true, minValue: 0, formatOptions: { maximumFractionDigits: 2 } } as const;
	const figure = (key: Figure, label: string) => <NumberField key={key} label={label} value={figures[key] ?? undefined} onChange={(value) => setFigures((now) => ({ ...now, [key]: value ?? null }))} maxValue={1000} {...exact} />;
	return (
		<Modal
			isOpen
			onOpenChange={(isOpen) => !isOpen && onClose()}
			isBusy={save.isPending}
			title={food ? f.edit : f.add}
			description={f.hint}
			footer={<><Button variant="secondary" onPress={onClose}>{t.common.cancel}</Button><Button isDisabled={!name.trim() || ready.some((unit) => !unit.name || !unit.grams)} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button></>}
		>
			<div className="flex flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				{food ? null : (
					<FoodLookup
						onFood={({ name: found, kcal, protein, carbs, fat }) => { setName(found); setFigures({ kcal, protein, carbs, fat }); setUnits([]); }}
						onUnits={setUnits}
					/>
				)}
				<TextField label={f.name} value={name} onChange={setName} maxLength={120} isRequired />
				<fieldset className="flex flex-col gap-3">
					<legend className="mb-2 text-sm text-muted">{f.units}</legend>
					{units.map((unit, index) => (
						// biome-ignore lint/suspicious/noArrayIndexKey: a unit being typed has no identity of its own
						<div key={index} className="flex items-end gap-2">
							<div className="grid min-w-0 flex-1 grid-cols-2 gap-3">
								<TextField label={f.unit} value={unit.name} onChange={(text) => putUnit(index, { name: text })} maxLength={30} />
								<NumberField label={f.unitGrams} value={unit.grams} onChange={(value) => putUnit(index, { grams: value })} {...exact} maxValue={5000} />
							</div>
							<RowActions
								label={fill(t.workouts.actionsOf, { name: unit.name || f.unit })}
								items={[...(index > 0 ? [{ id: "first", label: f.unitFirst }] : []), { id: "remove", label: t.common.delete, tone: "danger" as const }]}
								onAction={(id) => { const rest = units.filter((_, n) => n !== index); setUnits(id === "first" ? [unit, ...rest] : rest); }}
							/>
						</div>
					))}
					{units.length < MAX_UNITS ? <Button className="self-start" size="sm" variant="secondary" onPress={() => setUnits([...units, { name: "", grams: undefined }])}>{f.unitAdd}</Button> : null}
				</fieldset>
				<fieldset className="grid grid-cols-2 gap-3">
					<legend className="mb-2 text-sm text-muted">{f.per100}</legend>
					{figure("kcal", t.nutrition.names.calories)}
					{MACROS.map((macro) => figure(macro, t.nutrition.names[macro]))}
				</fieldset>
			</div>
		</Modal>
	);
}
