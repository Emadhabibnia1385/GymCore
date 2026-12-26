import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button, LtrText, Notice, StatusChip, TextAreaField } from "@nyxon/nasim";
import { useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { type CheckInRow, replyTo } from "./api";
import { ScoreRow } from "./ScoreRow";

const c = t.checkin;
const signed = (value: number) => `${value > 0 ? "+" : value < 0 ? "−" : ""}${formatNumber(Math.abs(value))}`;

/** One student's week for the coach, with the answer under it. */
export function CheckInItem({ row, named = true }: { row: CheckInRow; named?: boolean }) {
	const queryClient = useQueryClient();
	const [open, setOpen] = useState(row.reply === null);
	const [text, setText] = useState(row.reply ?? "");
	const send = useMutation({
		mutationFn: () => replyTo(row.id, text.trim()),
		onSuccess: async () => {
			setOpen(false);
			await queryClient.invalidateQueries({ queryKey: ["admin"] });
		},
	});
	const week = fill(c.week, { date: row.week });
	return (
		<li className="flex flex-col gap-3 rounded-field border border-border bg-surface p-4">
			<div className="flex items-start justify-between gap-3">
				<div className="flex min-w-0 flex-col">
					{named ? <Link to="/students/$id" params={{ id: String(row.person_id) }} className="font-medium underline-offset-4 hover:underline">{row.student}</Link> : <span className="font-medium">{week}</span>}
					{named ? <span className="text-xs text-muted">{week}</span> : null}
				</div>
				{row.low && !row.reply ? <StatusChip size="sm" tone="danger" label={c.low} /> : null}
			</div>
			<ScoreRow row={row} />
			{row.weight === null ? null : (
				<p className="text-sm">
					{c.weight}: {fill(c.kilo, { n: formatNumber(row.weight) })}
					{row.weight_change === null ? null : <span className="text-muted"> (<LtrText>{signed(row.weight_change)}</LtrText> {fill(c.change, { n: "" }).trim()})</span>}
				</p>
			)}
			{row.note ? <p className="whitespace-pre-line rounded-field bg-surface-secondary p-3 text-sm">{row.note}</p> : null}
			{send.isError ? <Notice tone="danger" role="alert">{send.error.message}</Notice> : null}
			{open ? (
				<>
					<TextAreaField label={c.reply} value={text} onChange={setText} rows={2} maxLength={2000} />
					<div><Button size="sm" isDisabled={!text.trim()} isPending={send.isPending} onPress={() => send.mutate()}>{c.send}</Button></div>
				</>
			) : (
				<div className="flex flex-col items-start gap-2 border-t border-separator pt-3">
					<p className="whitespace-pre-line text-sm"><span className="text-muted">{c.reply}: </span>{row.reply ?? text}</p>
					<Button size="sm" variant="secondary" onPress={() => setOpen(true)}>{c.edit}</Button>
				</div>
			)}
		</li>
	);
}
