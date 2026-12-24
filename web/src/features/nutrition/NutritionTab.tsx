import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, CopyButton, ErrorState, Notice, NumberField, PageSkeleton, RowActions, SectionCard, SelectField, StatusChip, SwitchField, TextAreaField } from "@nyxon/nasim";
import { useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { bodyQuery } from "@/features/body";
import { download } from "@/shared/download";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { type Day, deleteNutrition, type NutritionPlan, nutritionQuery, previewQuery, type Result, rulesQuery, saveNutrition, sendNutrition, type Target, unsendNutrition } from "./api";
import { CopyDialog } from "./CopyDialog";
import { type DayDraft, type Draft, startDraft, toBody } from "./form";
import { MacroBoard } from "./MacroBoard";

const n = t.nutrition;
const FIGURES = ["calories", "protein", "carbs", "fat"] as const;

/** The coach's calorie calculator for one student, and what was worked out before. */
export function NutritionTab({ person, name }: { person: number; name: string }) {
	const body = useQuery(bodyQuery(person));
	const plans = useQuery(nutritionQuery(person));
	const rules = useQuery(rulesQuery);
	if (body.isError || plans.isError || rules.isError) return <ErrorState onRetry={() => { void body.refetch(); void plans.refetch(); void rules.refetch(); }} />;
	if (body.isPending || plans.isPending || rules.isPending) return <PageSkeleton />;
	return (
		<div className="flex flex-col gap-4">
			<Calculator key={person} person={person} name={name} start={startDraft(body.data.profile, body.data.measurements, plans.data[0], rules.data)} />
			<History person={person} plans={plans.data} />
		</div>
	);
}

function Calculator({ person, name, start }: { person: number; name: string; start: Draft }) {
	const queryClient = useQueryClient();
	const [draft, setDraft] = useState(start);
	const set = (patch: Partial<Draft>) => setDraft((now) => ({ ...now, ...patch }));
	const request = toBody(draft);
	// The note changes nothing in the figures; without it, typing does not ask the server again.
	const preview = useQuery({ ...previewQuery(request && { ...request, note: null }), placeholderData: keepPreviousData });
	const navigate = useNavigate();
	const save = useMutation({
		mutationFn: async (then: "week" | "send") => {
			const plan = await saveNutrition(person, request!);
			if (then === "send") return (await sendNutrition(plan.id)).message;
			await navigate({ to: "/plans/nutrition/$id", params: { id: String(plan.id) } });
			return null;
		},
		onSettled: () => queryClient.invalidateQueries({ queryKey: nutritionQuery(person).queryKey }),
		onSuccess: () => set({ note: "" }),
	});
	const ready = request !== null && preview.isSuccess && !preview.isPlaceholderData;
	const exact = { reportWhileTyping: true, hideSteppers: true, formatOptions: { maximumFractionDigits: 2 } } as const;
	return (
		<>
			<SectionCard title={n.body} description={n.bodyHint}>
				<div className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-5">
					<SelectField label={t.body.gender} value={draft.gender} onChange={(value) => set({ gender: value as Draft["gender"] })} options={[{ value: "MALE", label: t.body.male }, { value: "FEMALE", label: t.body.female }]} />
					<NumberField label={t.body.age} value={draft.age} onChange={(age) => set({ age })} reportWhileTyping hideSteppers />
					<NumberField label={n.height} value={draft.height} onChange={(height) => set({ height })} {...exact} />
					<NumberField label={n.weight} value={draft.weight} onChange={(weight) => set({ weight })} {...exact} />
					<NumberField label={n.bodyFat} description={n.bodyFatHint} value={draft.bodyFat} onChange={(bodyFat) => set({ bodyFat })} {...exact} />
				</div>
			</SectionCard>
			<SectionCard title={n.targets}>
				<div className="flex flex-col gap-5">
					<DayFields title={draft.hasRest ? n.training : null} day={draft.training} onChange={(training) => set({ training })} />
					<SwitchField label={n.hasRest} description={n.hasRestHint} value={draft.hasRest} onChange={(hasRest) => set({ hasRest })} />
					{draft.hasRest ? <DayFields title={n.rest} day={draft.rest} onChange={(rest) => set({ rest })} /> : null}
				</div>
			</SectionCard>
			<SectionCard title={n.result}>
				<div className="flex flex-col gap-5">
					{request === null ? <p className="text-sm text-muted">{n.missing}</p> : preview.isError ? <Notice tone="danger" role="alert">{preview.error.message}</Notice> : preview.data ? <><MacroBoard result={preview.data} /><p className="text-sm text-muted">{fill(n.bmr, { n: formatNumber(preview.data.training.bmr) })}</p></> : <PageSkeleton />}
					{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
					{save.data ? <Notice tone="success" role="status">{save.data}</Notice> : null}
					<TextAreaField label={n.note} value={draft.note} onChange={(note) => set({ note })} rows={2} maxLength={1000} />
					<div className="flex flex-wrap gap-2">
						<Button isDisabled={!ready || save.isPending} isPending={save.isPending && save.variables === "week"} onPress={() => save.mutate("week")}>{n.writeWeek}</Button>
						<Button variant="secondary" isDisabled={!ready || save.isPending} isPending={save.isPending && save.variables === "send"} onPress={() => save.mutate("send")}>{n.saveSend}</Button>
						{ready && preview.data ? <CopyButton value={asText(name, preview.data, draft.note)} label={n.copy} /> : null}
					</div>
				</div>
			</SectionCard>
		</>
	);
}

function DayFields({ title, day, onChange }: { title: string | null; day: DayDraft; onChange: (day: DayDraft) => void }) {
	const field = (key: keyof Day, label: string, description: string) => (
		<NumberField key={key} label={label} description={description} value={day[key]} onChange={(value) => onChange({ ...day, [key]: value })} formatOptions={{ maximumFractionDigits: 2 }} reportWhileTyping hideSteppers />
	);
	return (
		<fieldset className="flex flex-col gap-3">
			{title ? <legend className="mb-2 font-semibold">{title}</legend> : null}
			<div className="grid grid-cols-2 gap-4 xl:grid-cols-4">
				{field("activity", n.activity, n.activityHint)}
				{field("change", n.change, n.changeHint)}
				{field("protein", n.protein, n.proteinHint)}
				{field("fat", n.fat, n.fatHint)}
			</div>
		</fieldset>
	);
}

/** The figures as a message the coach can paste into a chat. */
function asText(name: string, result: Result, note: string | null): string {
	const lines = (target: Target) => FIGURES.map((key) => `▫️ ${n.names[key]}: ${formatNumber(target[key])} ${n.units[key]}`);
	return [
		fill(n.textTitle, { name }),
		...(result.rest ? ["", `${n.training}:`, ...lines(result.training), "", `${n.rest}:`, ...lines(result.rest)] : lines(result.training)),
		...(note?.trim() ? ["", note.trim()] : []),
	].join("\n");
}

function History({ person, plans }: { person: number; plans: NutritionPlan[] }) {
	const queryClient = useQueryClient();
	const navigate = useNavigate();
	const [copying, setCopying] = useState<NutritionPlan | null>(null);
	const [removing, setRemoving] = useState<NutritionPlan | null>(null);
	const remove = useMutation({
		mutationFn: (plan: NutritionPlan) => deleteNutrition(plan.id),
		onSuccess: async () => { setRemoving(null); await queryClient.invalidateQueries({ queryKey: nutritionQuery(person).queryKey }); },
	});
	const deliver = useMutation({
		mutationFn: (plan: NutritionPlan) => (plan.sent ? unsendNutrition(plan.id) : sendNutrition(plan.id)),
		onSettled: () => queryClient.invalidateQueries({ queryKey: nutritionQuery(person).queryKey }),
	});
	if (plans.length === 0) return null;
	return (
		<SectionCard title={n.history}>
			{deliver.isError ? <Notice tone="danger" role="alert">{deliver.error.message}</Notice> : null}
			{deliver.isSuccess ? <Notice tone="success" role="status">{deliver.data.message}</Notice> : null}
			<ul className="flex flex-col gap-3">
				{plans.map((plan) => (
					<li key={plan.id} className="flex flex-col gap-2 rounded-field border border-border p-4">
						<div className="flex items-center justify-between gap-2">
							<span className="flex items-center gap-2">
								<h3 className="font-semibold tabular-nums">{plan.date}</h3>
								{plan.week ? <StatusChip size="sm" tone="info" label={n.week.has} /> : null}
								{plan.sent ? <StatusChip size="sm" tone="success" label={n.sent} /> : null}
							</span>
							<span className="flex items-center gap-1">
								<Button size="sm" onPress={() => void navigate({ to: "/plans/nutrition/$id", params: { id: String(plan.id) } })}>{plan.week ? n.week.open : n.week.write}</Button>
								<RowActions label={fill(t.workouts.actionsOf, { name: plan.date })} items={[...(plan.week ? [{ id: "copy", label: n.week.copyFor }] : []), ...(plan.sent ? [{ id: "download", label: n.download }, { id: "deliver", label: n.unsend }] : [{ id: "download", label: n.download }, { id: "deliver", label: n.send }, { id: "remove", label: t.common.delete, tone: "danger" as const }])]} onAction={(action) => (action === "copy" ? setCopying(plan) : action === "download" ? download(`/api/admin/nutrition/${plan.id}/pdf?download=true`) : action === "remove" ? setRemoving(plan) : deliver.mutate(plan))} />
							</span>
						</div>
						<Line title={plan.result.rest ? n.training : null} target={plan.result.training} />
						{plan.result.rest ? <Line title={n.rest} target={plan.result.rest} /> : null}
						<p className="text-xs text-muted">{fill(n.madeFrom, { weight: formatNumber(plan.weight), activity: formatNumber(plan.training.activity), change: changeText(plan.training.change) })}</p>
						{plan.note ? <p className="whitespace-pre-line text-sm">{plan.note}</p> : null}
					</li>
				))}
			</ul>
			{copying ? <CopyDialog plan={copying} onClose={() => setCopying(null)} /> : null}
			<ConfirmDialog isOpen={removing !== null} onOpenChange={(isOpen) => !isOpen && setRemoving(null)} tone="danger" title={n.removeTitle} description={n.removeBody} confirmLabel={t.manage.deleteGo} isPending={remove.isPending} onConfirm={() => { if (removing) remove.mutate(removing); }}>
				{remove.isError ? <Notice tone="danger" role="alert">{remove.error.message}</Notice> : null}
			</ConfirmDialog>
		</SectionCard>
	);
}

const changeText = (change: number) => (change === 0 ? n.same : fill(change < 0 ? n.down : n.up, { n: formatNumber(Math.abs(change)) }));

function Line({ title, target }: { title: string | null; target: Target }) {
	return (
		<p className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
			{title ? <span className="text-muted">{title}:</span> : null}
			{FIGURES.map((key) => <span key={key} className="tabular-nums">{n.names[key]} <strong>{formatNumber(target[key])}</strong> {n.units[key]}</span>)}
		</p>
	);
}
