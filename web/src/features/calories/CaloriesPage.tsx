import { queryOptions, useMutation, useQuery } from "@tanstack/react-query";
import { Button, ErrorState, Notice, NumberField, PageHeader, PageSkeleton, SectionCard, SelectField, StatCard } from "@nyxon/nasim";
import { useState } from "react";
import { apiFetch } from "@/shared/api";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";

const c = t.calories;
type Gender = "MALE" | "FEMALE";
type Start = { gender: Gender | null; age: number | null; height_cm: number | null; weight: number | null };
type Draft = Start & { activity: string; goal: string };
type Result = { bmr: number; maintain: number; loss: (number | null)[]; gain: number[]; target: number; protein: number; carbs: number; fat: number };

const startQuery = queryOptions({ queryKey: ["me", "calories"], queryFn: () => apiFetch<Start>("/api/me/calories") });
const calculate = (body: Draft) => apiFetch<Result>("/api/me/calories", { method: "POST", body: JSON.stringify(body) });
const optionsOf = (labels: Record<string, string>) => Object.entries(labels).map(([value, label]) => ({ value, label }));

export function CaloriesPage() {
	const { data, isPending, isError, refetch } = useQuery(startQuery);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={c.title} description={c.hint} />
			<Calculator start={data} />
		</div>
	);
}

function Calculator({ start }: { start: Start }) {
	const [draft, setDraft] = useState<Draft>({ ...start, activity: "moderate", goal: "maintain" });
	const set = (patch: Partial<Draft>) => setDraft((now) => ({ ...now, ...patch }));
	const run = useMutation({ mutationFn: calculate });
	const ready = draft.gender && draft.age && draft.height_cm && draft.weight;
	return (
		<>
			<SectionCard title={t.body.profile}>
				<div className="flex flex-col gap-4">
					<div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
						<SelectField label={t.body.gender} value={draft.gender} onChange={(value) => set({ gender: value as Gender })} options={[{ value: "MALE", label: t.body.male }, { value: "FEMALE", label: t.body.female }]} />
						<NumberField label={c.age} value={draft.age ?? undefined} minValue={18} maxValue={100} onChange={(value) => set({ age: value ?? null })} reportWhileTyping hideSteppers />
						<NumberField label={c.height} value={draft.height_cm ?? undefined} minValue={100} maxValue={250} onChange={(value) => set({ height_cm: value ?? null })} reportWhileTyping hideSteppers />
						<NumberField label={c.weight} value={draft.weight ?? undefined} minValue={30} maxValue={300} onChange={(value) => set({ weight: value ?? null })} reportWhileTyping formatOptions={{ maximumFractionDigits: 1 }} hideSteppers />
					</div>
					<div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
						<SelectField label={c.activity} value={draft.activity} onChange={(value) => set({ activity: String(value) })} options={optionsOf(c.activities)} />
						<SelectField label={c.goal} value={draft.goal} onChange={(value) => set({ goal: String(value) })} options={optionsOf(c.goals)} />
					</div>
					{run.isError ? <Notice tone="danger" role="alert">{run.error.message}</Notice> : null}
					<Button size="lg" isDisabled={!ready} isPending={run.isPending} onPress={() => run.mutate(draft)}>{c.go}</Button>
				</div>
			</SectionCard>
			{run.data ? <Results data={run.data} /> : null}
		</>
	);
}

function Results({ data }: { data: Result }) {
	const perDay = (value: number) => fill(c.perDay, { n: formatNumber(value) });
	const grams = (value: number) => fill(c.grams, { n: formatNumber(value) });
	return (
		<div role="status" className="flex flex-col gap-4">
			<div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
				<StatCard label={c.maintain} value={perDay(data.maintain)} />
				<StatCard label={c.bmr} value={perDay(data.bmr)} />
			</div>
			<div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
				<SectionCard title={c.loss}>{data.loss.some((value) => value !== null) ? <Paces values={data.loss} show={perDay} /> : <p className="text-sm">{c.noLoss}</p>}</SectionCard>
				<SectionCard title={c.gain}><Paces values={data.gain} show={perDay} /></SectionCard>
			</div>
			<SectionCard title={fill(c.macros, { n: formatNumber(data.target) })}>
				<div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
					<StatCard label={c.protein} value={grams(data.protein)} />
					<StatCard label={c.carbs} value={grams(data.carbs)} />
					<StatCard label={c.fat} value={grams(data.fat)} />
				</div>
			</SectionCard>
			<Notice tone="info">{c.warning}</Notice>
		</div>
	);
}

function Paces({ values, show }: { values: (number | null)[]; show: (value: number) => string }) {
	return (
		<ul className="flex flex-col gap-2">
			{values.map((value, index) => value === null ? null : (
				<li key={c.pace[index]} className="flex flex-wrap items-center justify-between gap-2 rounded-field border border-border p-3">
					<span className="text-sm text-muted">{c.pace[index]}</span>
					<span className="font-medium">{show(value)}</span>
				</li>
			))}
		</ul>
	);
}
