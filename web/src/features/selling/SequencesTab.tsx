import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ErrorState, Modal, Notice, PageSkeleton, SectionCard, SwitchField, TextAreaField } from "@nyxon/nasim";
import { useState } from "react";
import { FigureField } from "@/shared/FigureField";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { saveSequence, type Sequence, sequencesQuery, switchSequence } from "./api";

const s = t.sequences;
const MAX_STEPS = 10;
const when = (day: number | null) => (day === 0 ? s.sameDay : fill(s.dayN, { n: formatNumber(day ?? 0) }));

/** Messages that go by themselves, each in steps the coach can rewrite. */
export function SequencesTab() {
	const queryClient = useQueryClient();
	const { data, isPending, isError, refetch } = useQuery(sequencesQuery);
	const [editing, setEditing] = useState<Sequence | null>(null);
	const put = (saved: Sequence) => queryClient.setQueryData(sequencesQuery.queryKey, (all) => all?.map((one) => (one.trigger === saved.trigger ? saved : one)));
	const turn = useMutation({ mutationFn: ({ trigger, on }: { trigger: Sequence["trigger"]; on: boolean }) => switchSequence(trigger, on), onSuccess: put });
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	return (
		<>
			<p className="text-sm text-muted">{s.hint}</p>
			{turn.isError ? <Notice tone="danger" role="alert">{turn.error.message}</Notice> : null}
			<div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2 xl:grid-cols-3">
				{data.map((row) => (
					<SectionCard key={row.trigger} title={row.title} description={row.hint}>
						<div className="flex flex-col gap-4">
							<SwitchField label={s.on} value={turn.isPending && turn.variables.trigger === row.trigger ? turn.variables.on : row.active} onChange={(on) => turn.mutate({ trigger: row.trigger, on })} />
							{row.since ? <p className="text-sm text-muted">{fill(s.since, { date: row.since, n: formatNumber(row.sent) })}</p> : null}
							<ol className="flex flex-col gap-3">
								{row.steps.map((step) => (
									<li key={step.day} className="flex flex-col gap-1 rounded-field border border-border p-3">
										<span className="text-sm font-medium">{when(step.day)}</span>
										<p className="whitespace-pre-line break-words text-sm text-muted">{step.preview}</p>
									</li>
								))}
							</ol>
							<Button size="sm" variant="secondary" className="self-start" onPress={() => setEditing(row)}>{s.edit}</Button>
						</div>
					</SectionCard>
				))}
			</div>
			{editing ? <Editor sequence={editing} onClose={() => setEditing(null)} onSaved={(saved) => { put(saved); setEditing(null); }} /> : null}
		</>
	);
}

type Line = { key: number; id: string | null; day: number | null; text: string };

function Editor({ sequence, onClose, onSaved }: { sequence: Sequence; onClose: () => void; onSaved: (saved: Sequence) => void }) {
	const [lines, setLines] = useState<Line[]>(() => sequence.steps.map(({ id, day, text }, key) => ({ key, id, day, text })));
	const change = (key: number, patch: Partial<Line>) => setLines((all) => all.map((one) => (one.key === key ? { ...one, ...patch } : one)));
	const save = useMutation({ mutationFn: () => saveSequence(sequence.trigger, lines.map(({ id, day, text }) => ({ id, day: day ?? 0, text }))), onSuccess: onSaved });
	const isReady = lines.length > 0 && lines.every((one) => one.day !== null && one.text.trim());
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={sequence.title} description={s.placeholders} isBusy={save.isPending} footer={<Button isDisabled={!isReady} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>}>
			<div className="flex flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				{lines.map((one) => (
					<div key={one.key} className="flex flex-col gap-3 rounded-field border border-border p-3">
						<FigureField label={s.day} value={one.day} min={0} max={365} onChange={(day) => change(one.key, { day })} />
						<TextAreaField label={t.growth.text} value={one.text} onChange={(text) => change(one.key, { text })} rows={4} maxLength={1500} />
						{lines.length > 1 ? <Button size="sm" variant="danger-soft" className="self-start" onPress={() => setLines((all) => all.filter((other) => other.key !== one.key))}>{s.removeStep}</Button> : null}
					</div>
				))}
				{lines.length < MAX_STEPS ? <Button size="sm" variant="secondary" className="self-start" onPress={() => setLines((all) => [...all, { key: Math.max(...all.map((one) => one.key)) + 1, id: null, day: Math.max(...all.map((one) => one.day ?? 0)) + 3, text: "" }])}>{s.addStep}</Button> : null}
			</div>
		</Modal>
	);
}
