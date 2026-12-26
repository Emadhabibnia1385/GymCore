import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Button, Collapsible, EmptyState, KeyValueList, Notice, SectionCard, StatusChip, TextAreaField } from "@nyxon/nasim";
import { useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { type CheckIn, reviewCheckIn, SCORES, WORDS } from "./api";

const r = t.progress.report;

/** The student's reports, newest first; the coach answers them here. */
export function ReportsCard({ rows, name }: { rows: CheckIn[]; /** The student's name, for the coach only. */ name?: string }) {
	if (rows.length === 0) return name ? <SectionCard title={r.title}><EmptyState title={r.none} description={r.noneHint} /></SectionCard> : null;
	// Every report that waits stays open, and always the newest one.
	const newest = [...rows].reverse();
	const open = newest.filter((row, index) => index === 0 || !row.is_reviewed);
	const older = newest.filter((row) => !open.includes(row));
	const list = (some: CheckIn[]) => <ul className="flex flex-col gap-3">{some.map((row) => <Report key={row.id} row={row} name={name} />)}</ul>;
	return (
		<SectionCard title={r.title}>
			<div className="flex flex-col gap-3">
				{list(open)}
				{older.length > 0 ? <Collapsible title={fill(r.older, { n: formatNumber(older.length) })}>{list(older)}</Collapsible> : null}
			</div>
		</SectionCard>
	);
}

function Report({ row, name }: { row: CheckIn; name?: string }) {
	const queryClient = useQueryClient();
	const [isWriting, setWriting] = useState(false);
	const [text, setText] = useState(row.reply ?? "");
	const review = useMutation({
		mutationFn: (reply: string | null) => reviewCheckIn(row.id, reply),
		onSuccess: async () => { await queryClient.invalidateQueries({ queryKey: ["admin"] }); setWriting(false); },
	});
	const state = row.is_reviewed ? { tone: "neutral" as const, label: r.seen } : name ? { tone: "info" as const, label: r.fresh } : { tone: "info" as const, label: r.waiting };
	return (
		<li className="flex flex-col gap-3 rounded-field border border-border p-4">
			<div className="flex items-center justify-between gap-2">
				<h3 className="font-semibold tabular-nums">{row.date}</h3>
				<StatusChip size="sm" tone={state.tone} label={state.label} />
			</div>
			<dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-5">
				{SCORES.map((score) => row[score] === null ? null : <div key={score}><dt className="text-xs text-muted">{t.progress.scores[score]}</dt><dd className="font-medium tabular-nums">{fill(t.progress.habits.value, { n: formatNumber(row[score]) })}</dd></div>)}
			</dl>
			{WORDS.some((word) => row[word]) ? <KeyValueList items={WORDS.map((word) => !!row[word] && { label: r[word], value: <span className="whitespace-pre-line break-words">{row[word]}</span> })} /> : null}
			{row.reply && !isWriting ? <Notice tone="success" title={r.reply}><span className="whitespace-pre-line">{row.reply}</span></Notice> : null}
			{review.isError ? <Notice tone="danger" role="alert">{review.error.message}</Notice> : null}
			{!name ? null : isWriting ? (
				<div className="flex flex-col gap-3">
					<TextAreaField label={fill(r.replyLabel, { name })} description={r.replyHint} value={text} onChange={setText} rows={3} maxLength={3000} autoFocus />
					<div className="flex gap-2">
						<Button size="sm" isDisabled={!text.trim()} isPending={review.isPending} onPress={() => review.mutate(text)}>{r.send}</Button>
						<Button size="sm" variant="secondary" isDisabled={review.isPending} onPress={() => setWriting(false)}>{t.common.cancel}</Button>
					</div>
				</div>
			) : (
				<div className="flex gap-2">
					<Button size="sm" variant={row.is_reviewed ? "secondary" : "primary"} onPress={() => setWriting(true)}>{row.reply ? r.editReply : r.answer}</Button>
					{row.is_reviewed ? null : <Button size="sm" variant="secondary" isPending={review.isPending} onPress={() => review.mutate(null)}>{r.markSeen}</Button>}
				</div>
			)}
		</li>
	);
}
