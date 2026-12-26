import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, EmptyState, ErrorState, FilterChips, Notice, NumberField, PageHeader, PageSkeleton, SectionCard, TextAreaField } from "@nyxon/nasim";
import { useState } from "react";
import { fill, t } from "@/strings";
import { type CheckIn, mineQuery, SCORES, type ScoreKey, sendCheckIn } from "./api";
import { ScoreRow } from "./ScoreRow";

const c = t.checkin;

export function CheckInPage() {
	const { data, isPending, isError, refetch } = useQuery(mineQuery);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	const { current } = data;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={c.mine} description={data.on ? c.mineHint : undefined} />
			{current?.reply ? <SectionCard title={fill(c.week, { date: current.week })}><Week row={current} /></SectionCard>
				: data.on ? <Form current={current} />
				: <EmptyState title={c.off} />}
			{data.history.length ? (
				<SectionCard title={c.history}>
					<ul className="flex flex-col gap-3">
						{data.history.map((row) => (
							<li key={row.id} className="flex flex-col gap-3 rounded-field border border-border p-4">
								<span className="text-sm font-medium">{fill(c.week, { date: row.week })}</span>
								<Week row={row} />
							</li>
						))}
					</ul>
				</SectionCard>
			) : null}
		</div>
	);
}

function Week({ row }: { row: CheckIn }) {
	return (
		<div className="flex flex-col gap-3">
			<ScoreRow row={row} />
			{row.note ? <p className="whitespace-pre-line text-sm text-muted">{row.note}</p> : null}
			{row.reply ? <Notice tone="success" title={c.reply}><span className="whitespace-pre-line">{row.reply}</span></Notice> : null}
		</div>
	);
}

function Form({ current }: { current: CheckIn | null }) {
	const queryClient = useQueryClient();
	const [scores, setScores] = useState<Partial<Record<ScoreKey, number>>>(current ?? {});
	const [weight, setWeight] = useState<number | null>(current?.weight ?? null);
	const [note, setNote] = useState(current?.note ?? "");
	const { training, food, sleep, energy, stress } = scores;
	const answers = training && food && sleep && energy && stress ? { training, food, sleep, energy, stress } : null;
	const send = useMutation({
		mutationFn: (given: Record<ScoreKey, number>) => sendCheckIn({ ...given, weight, note: note.trim() || null }),
		onSuccess: async (mine) => {
			queryClient.setQueryData(mineQuery.queryKey, mine);
			await queryClient.invalidateQueries({ queryKey: ["me"] });
		},
	});
	return (
		<SectionCard title={c.cardAsk}>
			<div className="flex flex-col gap-5">
				{current ? <Notice tone="success" role="status">{c.sent}</Notice> : null}
				{SCORES.map((key) => (
					<div key={key} className="flex flex-col gap-2 [&>[role=radiogroup]]:justify-start [&>[role=group]]:justify-start">
						<span className="text-sm font-medium" aria-hidden>{c.ask[key]}</span>
						<FilterChips label={c.ask[key]} value={String(scores[key] ?? "")} onChange={(value) => setScores((now) => ({ ...now, [key]: Number(value) }))} options={c.levels[key].map((label, index) => ({ value: String(index + 1), label }))} />
					</div>
				))}
				<NumberField label={c.myWeight} value={weight ?? undefined} minValue={20} maxValue={400} formatOptions={{ maximumFractionDigits: 1 }} onChange={(value) => setWeight(value ?? null)} reportWhileTyping hideSteppers />
				<TextAreaField label={c.note} value={note} onChange={setNote} rows={3} maxLength={2000} />
				{send.isError ? <Notice tone="danger" role="alert">{send.error.message}</Notice> : null}
				{answers ? null : <p className="text-sm text-muted">{c.missingAnswers}</p>}
				<Button size="lg" isDisabled={!answers} isPending={send.isPending} onPress={() => { if (answers) send.mutate(answers); }}>{current ? c.resubmit : c.submit}</Button>
			</div>
		</SectionCard>
	);
}
