import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, EmptyState, ErrorState, Modal, PageHeader, PageSkeleton, RowActions, SelectField, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { DatePick, isoDay } from "@/shared/DatePick";
import { FigureField } from "@/shared/FigureField";
import { fill, t } from "@/strings";
import { type Challenge, type ChallengeBody, challengesQuery, deleteChallenge, type Metric, saveChallenge, switchHabits } from "./api";
import { ChallengeCard } from "./ChallengeCard";
import { Failed } from "./HabitCard";

const h = t.habits;
const METRICS: Metric[] = ["TRAINING_DAYS", "STEPS", "HABIT_DAYS"];
const MONTH = 30;

/** The coach's side: the switch for the whole section, and the challenges with their tables. */
export function ChallengesPage() {
	const queryClient = useQueryClient();
	const { data, isPending, isError, refetch } = useQuery(challengesQuery);
	const [editing, setEditing] = useState<Challenge | "new" | null>(null);
	const [removing, setRemoving] = useState<Challenge | null>(null);
	const [isOff, setOff] = useState(false);
	const turn = useMutation({ mutationFn: switchHabits, onSuccess: async () => { setOff(false); await queryClient.invalidateQueries({ queryKey: ["admin"] }); } });
	const remove = useMutation({ mutationFn: (id: number) => deleteChallenge(id), onSuccess: () => queryClient.invalidateQueries({ queryKey: challengesQuery.queryKey }), onSettled: () => setRemoving(null) });
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	if (!data.on) {
		return (
			<div className="flex flex-col gap-4">
				<PageHeader title={h.nav} />
				<Failed error={turn.error} />
				<EmptyState title={h.off} description={h.offCoach} action={<Button isPending={turn.isPending} onPress={() => turn.mutate(true)}>{h.turnOn}</Button>} />
			</div>
		);
	}
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={h.challenges} description={h.challengesHint} actions={<div className="flex items-center gap-2"><Button size="sm" onPress={() => setEditing("new")}>{h.newChallenge}</Button><RowActions label={h.nav} items={[{ id: "off", label: h.turnOff, tone: "danger" }]} onAction={() => setOff(true)} /></div>} />
			<Failed error={remove.error ?? turn.error} />
			{data.rows.length === 0 ? <EmptyState title={h.challengesNone} description={h.challengesNoneHint} /> : (
				<ul className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
					{data.rows.map((row) => <li key={row.id}><ChallengeCard row={row} showsTable actions={<RowActions label={row.title} items={[{ id: "edit", label: h.editChallenge }, { id: "delete", label: h.remove2, tone: "danger" }]} onAction={(id) => (id === "edit" ? setEditing(row) : setRemoving(row))} />} /></li>)}
				</ul>
			)}
			{editing ? <ChallengeForm row={editing === "new" ? null : editing} onClose={() => setEditing(null)} /> : null}
			<ConfirmDialog isOpen={removing !== null} onOpenChange={(open) => !open && setRemoving(null)} tone="danger" title={fill(h.deleteTitle, { title: removing?.title ?? "" })} description={h.deleteBody} confirmLabel={h.remove2} isPending={remove.isPending} onConfirm={() => { if (removing) remove.mutate(removing.id); }} />
			<ConfirmDialog isOpen={isOff} onOpenChange={setOff} title={h.turnOffTitle} description={h.turnOffBody} confirmLabel={h.turnOff} isPending={turn.isPending} onConfirm={() => turn.mutate(false)} />
		</div>
	);
}

function ChallengeForm({ row, onClose }: { row: Challenge | null; onClose: () => void }) {
	const queryClient = useQueryClient();
	const [body, setBody] = useState<ChallengeBody>(row ? { title: row.title, metric: row.metric, starts_on: row.starts_iso, ends_on: row.ends_iso, goal: row.goal, description: row.description } : { title: "", metric: "TRAINING_DAYS", starts_on: isoDay(0), ends_on: isoDay(MONTH), goal: null, description: null });
	const change = (next: Partial<ChallengeBody>) => setBody((now) => ({ ...now, ...next }));
	const save = useMutation({
		mutationFn: () => saveChallenge(row?.id ?? null, { ...body, title: body.title.trim() }),
		onSuccess: (rows) => { queryClient.setQueryData(challengesQuery.queryKey, rows); onClose(); },
	});
	return (
		<Modal isOpen isDismissable={false} isBusy={save.isPending} onOpenChange={(open) => !open && onClose()} title={row ? h.editChallenge : h.newChallenge} footer={<Button isDisabled={!body.title.trim() || !body.starts_on || !body.ends_on} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>}>
			<div className="flex flex-col gap-4">
				<Failed error={save.error} />
				<TextField label={h.challengeTitle} value={body.title} onChange={(title) => change({ title })} maxLength={80} isRequired />
				<SelectField label={h.metric} description={h.metricHints[body.metric]} value={body.metric} onChange={(metric) => change({ metric: metric as Metric })} options={METRICS.map((value) => ({ value, label: h.metrics[value] }))} />
				<div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
					<DatePick label={h.starts} value={body.starts_on} onChange={(starts_on) => change({ starts_on })} shortcuts={false} />
					<DatePick label={h.ends} value={body.ends_on} onChange={(ends_on) => change({ ends_on })} shortcuts={false} />
				</div>
				<FigureField label={`${h.goal} · ${h.units[body.metric]}`} value={body.goal} onChange={(goal) => change({ goal })} min={1} max={10_000_000} />
				<TextAreaField label={h.challengeText} value={body.description ?? ""} onChange={(description) => change({ description: description || null })} rows={3} maxLength={500} />
			</div>
		</Modal>
	);
}
