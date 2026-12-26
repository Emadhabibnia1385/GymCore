import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AreaChart, Button, ConfirmDialog, DateField, EmptyState, Modal, Notice, NumberField, RowActions, SectionCard, SelectField, StatusChip, type StatusTone, UsageBar } from "@nyxon/nasim";
import { useState } from "react";
import { type Measurement, type Size, SIZES, unitOf, withUnit } from "@/features/body/api";
import { axis } from "@/features/body/axis";
import { isoDay } from "@/shared/DatePick";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { deleteGoal, type Goal, type GoalStatus, saveGoal } from "./api";
import { pathSteps } from "./goalPath";

const g = t.progress.goals;
export const GOAL_TONE: Record<GoalStatus, StatusTone> = { WAITING: "neutral", ON_TRACK: "success", BEHIND: "warning", AWAY: "danger", REACHED: "success" };

type Props = { goals: Goal[]; rows: Measurement[]; request: string | null; /** The coach's student; the student's own page has none and only reads. */ person?: number };

export function GoalsCard({ goals, rows, request, person }: Props) {
	const queryClient = useQueryClient();
	const [editing, setEditing] = useState<Goal | "new" | null>(null);
	const [removing, setRemoving] = useState<Goal | null>(null);
	const refresh = () => queryClient.invalidateQueries({ queryKey: ["admin"] });
	const remove = useMutation({ mutationFn: (goal: Goal) => deleteGoal(goal.id), onSuccess: async () => { setRemoving(null); await refresh(); } });
	const isCoach = person !== undefined;
	return (
		<SectionCard title={g.title} description={request ? fill(isCoach ? g.request : g.mine, { text: request }) : g.hint} actions={isCoach ? <Button size="sm" onPress={() => setEditing("new")}>{g.add}</Button> : undefined}>
			{goals.length === 0 ? <EmptyState title={g.none} description={isCoach ? g.noneCoach : g.noneStudent} /> : (
				<ul className="flex flex-col gap-4">
					{goals.map((goal) => (
						<li key={goal.id} className="flex flex-col gap-3 rounded-field border border-border p-4">
							<div className="flex items-start justify-between gap-2">
								<div className="flex min-w-0 flex-col gap-1">
									<h3 className="flex flex-wrap items-center gap-2 font-semibold">{goal.label}<StatusChip size="sm" tone={GOAL_TONE[goal.status]} label={g.status[goal.status]} /></h3>
									<p className="text-sm text-muted tabular-nums">{fill(g.range, { start: withUnit(goal.start, goal.metric), target: withUnit(goal.target, goal.metric), due: goal.due_date })}</p>
								</div>
								{isCoach ? <RowActions label={fill(g.actions, { name: goal.label })} items={[{ id: "edit", label: g.edit }, { id: "delete", label: t.common.delete, tone: "danger" }]} onAction={(id) => (id === "edit" ? setEditing(goal) : setRemoving(goal))} /> : null}
							</div>
							<UsageBar warningAt={101} dangerAt={101} label={fill(g.now, { latest: withUnit(goal.latest, goal.metric) })} used={goal.percent} total={100} valueText={fill(g.percent, { n: formatNumber(goal.percent) })} />
							{goal.status === "WAITING" ? null : (
								<>
									<p className="text-sm text-muted">{fill(g.expected, { n: formatNumber(goal.expected) })}{goal.forecast ? ` · ${fill(g.forecast, { date: goal.forecast })}` : ""}</p>
									<PathChart goal={goal} rows={rows} />
								</>
							)}
						</li>
					))}
				</ul>
			)}
			{isCoach && editing ? <GoalDialog person={person} goal={editing === "new" ? null : editing} taken={goals.map((goal) => goal.metric)} onClose={() => setEditing(null)} onSaved={refresh} /> : null}
			<ConfirmDialog isOpen={removing !== null} onOpenChange={(isOpen) => !isOpen && setRemoving(null)} tone="danger" title={g.removeTitle} description={g.removeBody} confirmLabel={t.manage.deleteGo} isPending={remove.isPending} onConfirm={() => { if (removing) remove.mutate(removing); }}>
				{remove.isError ? <Notice tone="danger" role="alert">{remove.error.message}</Notice> : null}
			</ConfirmDialog>
		</SectionCard>
	);
}

const shortDay = new Intl.DateTimeFormat("fa-IR-u-ca-persian", { month: "short", day: "numeric", timeZone: "UTC" });
const fullDay = new Intl.DateTimeFormat("fa-IR-u-ca-persian", { dateStyle: "long", timeZone: "UTC" });

function PathChart({ goal, rows }: { goal: Goal; rows: Measurement[] }) {
	const steps = pathSteps(goal, rows);
	const values = steps.flatMap((step) => (step.actual === null ? [step.planned] : [step.planned, step.actual]));
	const lines = axis(Math.min(...values), Math.max(...values));
	const from = lines[0]!;
	const every = Math.ceil(steps.length / 5);
	const point = (value: number | null) => ({ value: value === null ? null : value - from, text: value === null ? t.body.unknown : withUnit(value, goal.metric) });
	return (
		<AreaChart
			title={fill(g.chart, { field: goal.label })}
			summary={fill(g.summary, { field: goal.label, start: withUnit(goal.start, goal.metric), latest: withUnit(goal.latest, goal.metric), target: withUnit(goal.target, goal.metric) })}
			empty={t.body.chartEmpty}
			ticks={steps.map(({ iso }, index) => ({ key: iso, label: index % every === 0 ? shortDay.format(new Date(iso)) : "", title: fullDay.format(new Date(iso)) }))}
			series={[
				{ key: "actual", label: g.actual, points: steps.map((step) => point(step.actual)) },
				{ key: "path", label: g.path, points: steps.map((step) => point(step.planned)) },
			]}
			yTicks={lines.map((value) => ({ value: value - from, label: formatNumber(value) }))}
			note={fill(t.body.chartScale, { from: withUnit(from, goal.metric) })}
			table={{ showLabel: t.body.showTable, label: fill(g.chart, { field: goal.label }), stepHeader: t.body.date }}
		/>
	);
}

function GoalDialog({ person, goal, taken, onClose, onSaved }: { person: number; goal: Goal | null; taken: Size[]; onClose: () => void; onSaved: () => Promise<unknown> }) {
	const free = SIZES.filter((size) => size === goal?.metric || !taken.includes(size));
	const [metric, setMetric] = useState<Size>(goal?.metric ?? free[0] ?? "weight");
	const [target, setTarget] = useState<number | undefined>(goal?.target);
	const [start, setStart] = useState<number | undefined>(goal?.start);
	const [startOn, setStartOn] = useState(goal?.start_iso ?? "");
	const [due, setDue] = useState(goal?.due_iso ?? isoDay(90));
	const save = useMutation({
		mutationFn: () => saveGoal(person, goal?.id ?? null, { metric, target: target!, due_on: due, start: start ?? null, start_on: start === undefined ? null : startOn || null }),
		onSuccess: async () => { await onSaved(); onClose(); },
	});
	const unit = unitOf(metric);
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={goal ? g.edit : g.add} isBusy={save.isPending} footer={<Button isDisabled={target === undefined || !due} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>}>
			<div className="flex flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				<SelectField label={g.metric} value={metric} onChange={(value) => value && setMetric(value as Size)} options={free.map((size) => ({ value: size, label: t.body.fields[size] }))} />
				<div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
					<NumberField label={fill(g.target, { unit })} value={target} onChange={setTarget} reportWhileTyping formatOptions={{ maximumFractionDigits: 2 }} hideSteppers isRequired />
					<DateField label={g.due} value={due} minValue={isoDay(1)} onChange={setDue} isRequired />
					<NumberField label={fill(g.start, { unit })} description={g.startHint} value={start} onChange={setStart} reportWhileTyping formatOptions={{ maximumFractionDigits: 2 }} hideSteppers />
					{start === undefined ? null : <DateField label={g.startOn} value={startOn} maxValue={isoDay(0)} onChange={setStartOn} />}
				</div>
			</div>
		</Modal>
	);
}
