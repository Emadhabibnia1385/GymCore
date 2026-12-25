import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useBlocker } from "@tanstack/react-router";
import { Button, Collapsible, ConfirmDialog, DecisionBar, ErrorState, FilterChips, Notice, PageHeader, PageSkeleton, RowActions, SearchPicker, SectionCard, StatusChip, SwitchField, TextAreaField, TextField } from "@nyxon/nasim";
import { useMemo, useState } from "react";
import { download } from "@/shared/download";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { foodsQuery, getNutrition, nutritionPlanQuery, type NutritionPlan, type Rules, rulesQuery, saveWeek, sendNutrition, sendNutritionToMe, unsendNutrition, weeksQuery } from "./api";
import { CopyDialog } from "./CopyDialog";
import { DayTotals } from "./DayTotals";
import { FoodDialog } from "./FoodDialog";
import { MealEditor } from "./MealEditor";
import { PlanView } from "./PlanView";
import { offTarget, scaleWeek } from "./scale";
import { addMeal, changeDay, cleaned, copyDay, daySums, emptyWeek, fromFood, isEmpty, type Item, MAX_MEALS, removeMeal, type Week } from "./week";
import { targetOf, WeekBars } from "./WeekBars";

const n = t.nutrition;
const w = n.week;
type Draft = { title: string; note: string; week: Week };
type Action = "send" | "unsend" | "me" | "download";

const startOf = (plan: NutritionPlan, rules: Rules): Draft => ({ title: plan.title, note: plan.note ?? (plan.week ? "" : rules.note), week: plan.week ?? emptyWeek(rules.meals) });

/** The coach writes one student's week of meals here. */
export function WeekPage({ id }: { id: number }) {
	// The draft belongs to this screen: a refetch behind it would throw away what is being typed.
	const query = useQuery({ ...nutritionPlanQuery(id), refetchOnWindowFocus: false, staleTime: Number.POSITIVE_INFINITY });
	const rules = useQuery(rulesQuery);
	if (query.isError || rules.isError) return <ErrorState as="h1" onRetry={() => { void query.refetch(); void rules.refetch(); }} />;
	if (query.isPending || rules.isPending) return <PageSkeleton />;
	return <WeekBuilder key={id} plan={query.data} rules={rules.data} />;
}

function WeekBuilder({ plan, rules }: { plan: NutritionPlan; rules: Rules }) {
	const queryClient = useQueryClient();
	const [draft, setDraft] = useState(() => startOf(plan, rules));
	const [dirty, setDirty] = useState(false);
	const [view, setView] = useState<"edit" | "preview">("edit");
	const [asking, setAsking] = useState<"send" | "unsend" | null>(null);
	const [copying, setCopying] = useState(false);
	const change = (patch: Partial<Draft>) => { setDraft((now) => ({ ...now, ...patch })); setDirty(true); };
	const blocker = useBlocker({ shouldBlockFn: () => dirty, enableBeforeUnload: () => dirty, withResolver: true });

	const store = async () => {
		const week = cleaned(draft.week);
		const saved = await saveWeek(plan.id, { title: draft.title.trim(), note: draft.note.trim() || null, week: isEmpty(week) ? null : week });
		queryClient.setQueryData(nutritionPlanQuery(plan.id).queryKey, saved);
		setDraft((now) => ({ ...now, week }));
		setDirty(false);
	};
	const refreshLists = () => Promise.all([["admin", "nutrition"], ["admin", "student"], weeksQuery.queryKey].map((queryKey) => queryClient.invalidateQueries({ queryKey, refetchType: "none" })));
	const save = useMutation({ mutationFn: store, onSuccess: refreshLists });
	// Whatever leaves this page leaves as it is on screen, so it is stored first.
	const act = useMutation({
		mutationFn: async (action: Action) => {
			if (dirty) await store();
			if (action === "download") { download(`/api/admin/nutrition/${plan.id}/pdf?download=true`); return null; }
			if (action === "me") return sendNutritionToMe(plan.id);
			const done = await (action === "send" ? sendNutrition(plan.id) : unsendNutrition(plan.id));
			queryClient.setQueryData(nutritionPlanQuery(plan.id).queryKey, (now?: NutritionPlan) => now && { ...now, sent: action === "send" });
			return done;
		},
		onSettled: () => setAsking(null),
		onSuccess: refreshLists,
	});
	const busy = save.isPending || act.isPending;
	const named = Boolean(draft.title.trim()) && draft.week.meals.every((meal) => meal.title.trim());
	const error = save.error ?? act.error;
	const shown: NutritionPlan = { ...plan, title: draft.title, note: draft.note.trim() || null, week: isEmpty(cleaned(draft.week)) ? null : cleaned(draft.week) };

	return (
		<div className="flex flex-col gap-4">
			<PageHeader
				title={plan.name}
				description={`${draft.title} · ${plan.date}`}
				backHref={`/students/${plan.person_id}`}
				meta={<StatusChip size="sm" tone={plan.sent ? "success" : "warning"} label={plan.sent ? n.sent : t.workouts.draft} />}
				actions={
					<div className="flex flex-wrap gap-2">
						<Button size="sm" variant="secondary" isDisabled={busy || !named} isPending={act.isPending && act.variables === "download"} onPress={() => act.mutate("download")}>{n.download}</Button>
						<Button size="sm" variant="secondary" isDisabled={busy || !named} isPending={act.isPending && act.variables === "me"} onPress={() => act.mutate("me")}>{n.sendMe}</Button>
						{plan.week ? <Button size="sm" variant="secondary" isDisabled={busy || dirty} onPress={() => setCopying(true)}>{w.copyFor}</Button> : null}
						{plan.sent ? <Button size="sm" variant="danger-soft" isDisabled={busy} onPress={() => setAsking("unsend")}>{n.unsend}</Button> : null}
					</div>
				}
			/>
			{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
			{act.data && !dirty ? <Notice tone="success" role="status">{act.data.message}</Notice> : plan.sent ? <Notice tone="info">{w.live}</Notice> : null}
			<FilterChips label={w.view} value={view} onChange={(value) => setView(value === "preview" ? "preview" : "edit")} options={[{ value: "edit", label: w.edit }, { value: "preview", label: w.preview }]} />

			{view === "preview" ? <PlanView plan={shown} /> : <Editor plan={plan} draft={draft} onChange={change} />}

			<DecisionBar label={w.save} summary={dirty ? t.workouts.build.unsaved : fill(w.average, { n: formatNumber(Math.round(draft.week.days.reduce((sum, day) => sum + daySums(day).kcal, 0) / 7)) })}>
				<DecisionBar.Action label={w.save} tone="secondary" isDisabled={!dirty || !named || busy} isPending={save.isPending} onPress={() => save.mutate()} />
				<DecisionBar.Action label={plan.sent ? w.resend : n.send} isDisabled={!named || busy} isPending={act.isPending && act.variables === "send"} onPress={() => setAsking("send")} />
			</DecisionBar>

			{copying ? <CopyDialog plan={plan} onClose={() => setCopying(false)} /> : null}
			<ConfirmDialog isOpen={asking === "send"} onOpenChange={(isOpen) => !isOpen && setAsking(null)} title={fill(t.workouts.build.sendTitle, { name: plan.name })} description={w.sendBody} confirmLabel={t.workouts.build.sendGo} isPending={act.isPending} onConfirm={() => act.mutate("send")} />
			<ConfirmDialog isOpen={asking === "unsend"} onOpenChange={(isOpen) => !isOpen && setAsking(null)} tone="danger" title={n.unsend} description={t.workouts.build.unsendBody} confirmLabel={n.unsend} isPending={act.isPending} onConfirm={() => act.mutate("unsend")} />
			<ConfirmDialog isOpen={blocker.status === "blocked"} onOpenChange={(isOpen) => !isOpen && blocker.reset?.()} tone="danger" title={t.workouts.build.leaveTitle} description={t.workouts.build.leaveBody} confirmLabel={t.workouts.build.leaveGo} onConfirm={() => blocker.proceed?.()} />
		</div>
	);
}

function Editor({ plan, draft, onChange }: { plan: NutritionPlan; draft: Draft; onChange: (patch: Partial<Draft>) => void }) {
	const bank = useQuery(foodsQuery);
	const [index, setIndex] = useState(0);
	const [adding, setAdding] = useState<number | null>(null); // the meal a new food is for
	const foods = useMemo(() => new Map((bank.data ?? []).map((food) => [food.name, food])), [bank.data]);
	const [checking, setChecking] = useState(false); // the sizes were fitted: say how near each day came
	const { week } = draft;
	const day = week.days[index]!;
	const set = (next: Week) => onChange({ week: next });
	const fitted = (from: Week) => scaleWeek(from, (one) => targetOf(one, plan.result));
	const setItems = (m: number, items: Item[]) => set(changeDay(week, index, { meals: day.meals.map((one, k) => (k === m ? items : one)) }));
	const others = w.days.map((name, to) => ({ name, to })).filter((one) => one.to !== index);
	return (
		<>
			<SectionCard title={w.info}>
				<div className="flex flex-col gap-4">
					<TextField label={w.titleField} value={draft.title} onChange={(title) => onChange({ title })} maxLength={150} isRequired />
					<StartFrom plan={plan.id} onPlan={(from) => { if (from.week) onChange({ week: fitted(from.week), title: from.title, note: from.note ?? "" }); }} />
					<Collapsible title={w.meals} description={w.mealsHint}><MealNames week={week} onWeek={set} /></Collapsible>
				</div>
			</SectionCard>
			{bank.isError ? <Notice tone="danger" role="alert">{bank.error.message}</Notice> : null}
			<SectionCard
				title={fill(w.dayOf, { day: w.days[index]! })}
				description={w.pickDay}
				actions={<RowActions label={fill(w.copyLabel, { day: w.days[index]! })} items={[{ id: "all", label: w.copyAll }, ...others.map(({ name, to }) => ({ id: String(to), label: fill(w.copyTo, { day: name }) })), { id: "clear", label: w.clear, tone: "danger" as const }]} onAction={(id) => set(id === "clear" ? changeDay(week, index, { meals: week.meals.map(() => []) }) : copyDay(week, index, id === "all" ? others.map((one) => one.to) : [Number(id)]))} />}
			>
				<div className="flex flex-col gap-5">
					<WeekBars week={week} result={plan.result} day={index} onDay={setIndex} />
					{isEmpty(week) ? null : <div><Button size="sm" variant="secondary" onPress={() => { set(fitted(week)); setChecking(true); }}>{w.fitNow}</Button></div>}
					<DayTotals sums={daySums(day)} target={targetOf(day, plan.result)} />
					{checking && daySums(day).kcal > 0 ? <FitNotice missed={offTarget(day, targetOf(day, plan.result))} /> : null}
					{plan.result.rest ? <SwitchField label={w.isRest} value={day.rest} onChange={(rest) => set(changeDay(week, index, { rest }))} /> : null}
				</div>
			</SectionCard>
			{week.meals.map((meal, m) => (
				// biome-ignore lint/suspicious/noArrayIndexKey: two meals may share a name
				<MealEditor key={`${index}-${m}`} meal={meal} items={day.meals[m]!} foods={foods} onNewFood={() => setAdding(m)} onItems={(items) => setItems(m, items)} />
			))}
			<TextAreaField label={w.notes} description={w.notesHint} value={draft.note} onChange={(note) => onChange({ note })} rows={6} maxLength={1000} />
			{adding === null ? null : <FoodDialog food={null} onSaved={(food) => setItems(adding, [...day.meals[adding]!, fromFood(food)])} onClose={() => setAdding(null)} />}
		</>
	);
}

/** Whether the day's foods reach its protein, carbs and fat, and by how much they miss. */
function FitNotice({ missed }: { missed: ReturnType<typeof offTarget> }) {
	if (missed.length === 0) return <Notice tone="success" role="status">{w.fitDone}</Notice>;
	const list = missed.map(({ macro, grams }) => fill(grams > 0 ? w.fitOver : w.fitUnder, { macro: n.names[macro], n: formatNumber(Math.abs(grams)) })).join("، ");
	return <Notice tone="warning" role="status">{fill(w.fitMissed, { list })}</Notice>;
}

/** Any week already written, this student's or another's, as the beginning of this one. */
function StartFrom({ plan, onPlan }: { plan: number; onPlan: (from: NutritionPlan) => void }) {
	const weeks = useQuery(weeksQuery);
	const load = useMutation({ mutationFn: getNutrition, onSuccess: onPlan });
	const rows = (weeks.data ?? []).filter((row) => row.id !== plan);
	if (rows.length === 0) return null;
	return (
		<div className="flex flex-col gap-2">
			<div className="md:w-96"><SearchPicker label={w.startFrom} placeholder={w.startHint} items={rows.map((row) => ({ id: String(row.id), label: row.name, description: `${row.title} · ${row.date}` }))} onPick={(row) => load.mutate(Number(row.id))} /></div>
			{load.isError ? <Notice tone="danger" role="alert">{load.error.message}</Notice> : null}
			{load.isSuccess ? <Notice tone="success" role="status">{fill(w.started, { name: load.data.name })}</Notice> : null}
		</div>
	);
}

function MealNames({ week, onWeek }: { week: Week; onWeek: (week: Week) => void }) {
	const put = (index: number, patch: Partial<Week["meals"][number]>) => onWeek({ ...week, meals: week.meals.map((meal, k) => (k === index ? { ...meal, ...patch } : meal)) });
	return (
		<div className="flex flex-col gap-3">
			{week.meals.map((meal, index) => (
				// biome-ignore lint/suspicious/noArrayIndexKey: two meals may share a name
				<div key={index} className="flex items-end gap-2">
					<div className="grid min-w-0 flex-1 grid-cols-2 gap-2">
						<TextField label={fill(w.mealName, { n: formatNumber(index + 1) })} value={meal.title} onChange={(title) => put(index, { title })} maxLength={40} isRequired />
						<TextField label={w.mealTime} value={meal.time ?? ""} onChange={(time) => put(index, { time })} maxLength={60} />
					</div>
					{week.meals.length > 1 ? <Button size="sm" variant="ghost" aria-label={fill(w.removeMeal, { meal: meal.title })} onPress={() => onWeek(removeMeal(week, index))}>{t.common.delete}</Button> : null}
				</div>
			))}
			{week.meals.length < MAX_MEALS ? <div><Button size="sm" variant="secondary" onPress={() => onWeek(addMeal(week, w.mealUnnamed))}>{w.addMeal}</Button></div> : null}
		</div>
	);
}
