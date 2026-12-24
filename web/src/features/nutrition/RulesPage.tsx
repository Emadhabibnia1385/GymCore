import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, ErrorState, Notice, NumberField, PageHeader, PageSkeleton, SectionCard, SwitchField, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { type Day, type Line, resetRules, type Rules, rulesQuery, saveRules } from "./api";
import { PRESETS } from "./presets";
import { MAX_MEALS } from "./week";

const r = t.rules;
const n = t.nutrition;
type Loose<T> = { [K in keyof T]: T[K] | undefined };
type Draft = Omit<Rules, "formula" | "training" | "rest"> & { formula: Omit<Rules["formula"], "male" | "female"> & { male: Loose<Line>; female: Loose<Line> }; training: Loose<Day>; rest: Loose<Day> };

const LINE: [keyof Line, string][] = [["weight", r.weight], ["height", r.height], ["age", r.age], ["base", r.base]];
const DAY: [keyof Day, string, string][] = [["activity", n.activity, n.activityHint], ["change", n.change, n.changeHint], ["protein", n.protein, n.proteinHint], ["fat", n.fat, n.fatHint]];
const full = (figures: object) => Object.values(figures).every((value) => value !== undefined);

/** The coach's own formula, starting figures, meals and standing notes. */
export function RulesPage() {
	const query = useQuery({ ...rulesQuery, refetchOnWindowFocus: false });
	const [version, setVersion] = useState(0);
	if (query.isPending) return <PageSkeleton />;
	if (query.isError) return <ErrorState as="h1" onRetry={() => void query.refetch()} />;
	return <Form key={version} start={query.data} onReset={() => setVersion((now) => now + 1)} />;
}

function Form({ start, onReset }: { start: Rules; onReset: () => void }) {
	const queryClient = useQueryClient();
	const [draft, setDraft] = useState<Draft>(start);
	const [resetting, setResetting] = useState(false);
	const store = (rules: Rules) => queryClient.setQueryData(rulesQuery.queryKey, rules);
	const save = useMutation({ mutationFn: () => saveRules(draft as Rules), onSuccess: store });
	const reset = useMutation({ mutationFn: resetRules, onSuccess: (rules) => { store(rules); onReset(); } });
	const set = (patch: Partial<Draft>) => { setDraft((now) => ({ ...now, ...patch })); save.reset(); };
	const setFormula = (patch: Partial<Draft["formula"]>) => set({ formula: { ...draft.formula, ...patch } });
	const setMeal = (at: number, patch: Partial<Draft["meals"][number]>) => set({ meals: draft.meals.map((meal, i) => (i === at ? { ...meal, ...patch } : meal)) });
	const { male, female } = draft.formula;
	const ready = [male, female, draft.training, draft.rest].every(full) && draft.meals.every((meal) => meal.title.trim());

	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={r.title} description={r.hint} />
			<SectionCard title={r.formula} description={r.formulaHint}>
				<div className="flex flex-col gap-5">
					<div className="flex flex-wrap items-center gap-2">
						<span className="text-sm text-muted">{r.ready}</span>
						{(Object.keys(PRESETS) as (keyof typeof PRESETS)[]).map((key) => <Button key={key} size="sm" variant="secondary" onPress={() => setFormula(PRESETS[key])}>{r.presets[key]}</Button>)}
					</div>
					{(["male", "female"] as const).map((sex) => (
						<Figures key={sex} title={r[sex]} fields={LINE} value={draft.formula[sex]} onChange={(line) => setFormula({ [sex]: line })} digits={3} />
					))}
					<SwitchField label={r.leanBmr} description={r.leanHint} value={draft.formula.lean_bmr} onChange={(lean_bmr) => setFormula({ lean_bmr })} />
					<SwitchField label={r.leanProtein} description={r.leanHint} value={draft.formula.lean_protein} onChange={(lean_protein) => setFormula({ lean_protein })} />
				</div>
			</SectionCard>
			<SectionCard title={r.starts} description={r.startsHint}>
				<div className="flex flex-col gap-5">
					<Figures title={n.training} fields={DAY} value={draft.training} onChange={(training) => set({ training })} digits={3} />
					<Figures title={n.rest} fields={DAY} value={draft.rest} onChange={(rest) => set({ rest })} digits={3} />
				</div>
			</SectionCard>
			<div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
				<SectionCard title={r.meals} description={r.mealsHint}>
					<div className="flex flex-col gap-4">
						{draft.meals.map((meal, at) => (
							// biome-ignore lint/suspicious/noArrayIndexKey: a meal has no identity but its place
							<div key={at} className="grid grid-cols-[1fr_1fr_auto] items-end gap-3">
								<TextField label={fill(r.mealName, { n: formatNumber(at + 1) })} value={meal.title} onChange={(title) => setMeal(at, { title })} maxLength={40} />
								<TextField label={r.mealTime} value={meal.time ?? ""} onChange={(time) => setMeal(at, { time: time || null })} maxLength={60} />
								<Button variant="ghost" isDisabled={draft.meals.length === 1} aria-label={fill(n.week.removeMeal, { meal: meal.title })} onPress={() => set({ meals: draft.meals.filter((_, i) => i !== at) })}>{t.common.delete}</Button>
							</div>
						))}
						<Button variant="secondary" isDisabled={draft.meals.length >= MAX_MEALS} onPress={() => set({ meals: [...draft.meals, { title: "", time: null }] })}>{n.week.addMeal}</Button>
					</div>
				</SectionCard>
				<SectionCard title={r.note} description={r.noteHint}>
					<TextAreaField label={r.note} value={draft.note} onChange={(note) => set({ note })} rows={8} maxLength={1000} />
				</SectionCard>
			</div>
			{save.isError || reset.isError ? <Notice tone="danger" role="alert">{(save.error ?? reset.error)?.message}</Notice> : null}
			{save.isSuccess ? <Notice tone="success" role="status">{r.saved}</Notice> : null}
			{ready ? null : <p className="text-sm text-muted">{r.incomplete}</p>}
			<div className="flex flex-wrap gap-2">
				<Button size="lg" isDisabled={!ready} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>
				<Button size="lg" variant="secondary" onPress={() => setResetting(true)}>{r.reset}</Button>
			</div>
			<ConfirmDialog isOpen={resetting} onOpenChange={setResetting} tone="danger" title={r.resetTitle} description={r.resetBody} confirmLabel={r.reset} isPending={reset.isPending} onConfirm={() => reset.mutate()} />
		</div>
	);
}

function Figures<K extends string>({ title, fields, value, onChange, digits }: { title: string; fields: readonly (readonly [K, string, string?])[]; value: Record<K, number | undefined>; onChange: (value: Record<K, number | undefined>) => void; digits: number }) {
	return (
		<fieldset>
			<legend className="mb-2 font-semibold">{title}</legend>
			<div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
				{fields.map(([key, label, description]) => (
					<NumberField key={key} label={label} description={description} value={value[key]} onChange={(figure) => onChange({ ...value, [key]: figure })} formatOptions={{ maximumFractionDigits: digits }} reportWhileTyping hideSteppers />
				))}
			</div>
		</fieldset>
	);
}
