import { useMutation, useQueryClient } from "@tanstack/react-query";
import { BottomSheet, Button, FilterChips, Notice, NumberField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { DatePick, isoDay } from "@/shared/DatePick";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { createTerm, updateTerm } from "./api";
import { MONTHS, monthsBetween, termEnd } from "./term";

const g = t.manage;
const m = g.term;
export type TermDraft = { courseId: number | null; clientId: number; end: string | null; tuition: number };

/** A remote student's course: from one day to another, its fee, and what was already paid for it. */
export function TermFormSheet({ draft, onClose, onSaved }: { draft: TermDraft | null; onClose: () => void; onSaved?: (id: number) => void }) {
	return (
		<BottomSheet isOpen={draft !== null} onOpenChange={(open) => !open && onClose()} title={draft?.courseId ? g.editCourse : m.title}>
			{draft ? <Form key={draft.courseId ?? "new"} draft={draft} onClose={onClose} onSaved={onSaved} /> : null}
		</BottomSheet>
	);
}

function Form({ draft, onClose, onSaved }: { draft: TermDraft; onClose: () => void; onSaved?: (id: number) => void }) {
	const queryClient = useQueryClient();
	const editing = draft.courseId !== null;
	const [start, setStart] = useState(isoDay(0));
	const [end, setEnd] = useState(draft.end ?? termEnd(isoDay(0), 1));
	const [tuition, setTuition] = useState<number | undefined>(draft.tuition || undefined);
	const [paid, setPaid] = useState<number | undefined>();
	const [paidAt, setPaidAt] = useState(isoDay(0));
	const [note, setNote] = useState("");
	const save = useMutation({
		mutationFn: async () => {
			if (draft.courseId) {
				await updateTerm(draft.courseId, { end_date: end, tuition: tuition ?? 0 });
				return draft.courseId;
			}
			return (await createTerm({ client_id: draft.clientId, start_date: start, end_date: end, tuition: tuition ?? 0, paid: paid ?? 0, paid_at: paidAt, note: note.trim() || null })).id;
		},
		onSuccess: async (id) => {
			await queryClient.invalidateQueries({ queryKey: ["admin"] });
			onSaved?.(id);
			onClose();
		},
	});
	const moveStart = (day: string) => {
		const months = monthsBetween(start, end);
		setStart(day);
		if (day && months) setEnd(termEnd(day, months));
	};
	const money = { formatOptions: { useGrouping: true }, minValue: 0 } as const;
	return (
		<div className="flex flex-col gap-4">
			{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
			{editing ? null : (
				<>
					<p className="text-sm text-muted">{m.hint}</p>
					<DatePick label={g.startDate} value={start} onChange={moveStart} />
					<FilterChips label={m.length} value={String(monthsBetween(start, end) ?? "")} onChange={(value) => start && setEnd(termEnd(start, Number(value)))} options={MONTHS.map((n) => ({ value: String(n), label: fill(m.months, { n: formatNumber(n) }) }))} />
				</>
			)}
			<DatePick label={m.end} value={end} onChange={setEnd} shortcuts={false} />
			<NumberField label={g.tuition} value={tuition} onChange={setTuition} {...money} />
			{editing ? null : (
				<>
					<NumberField label={m.paid} description={m.paidHint} value={paid} onChange={setPaid} reportWhileTyping {...money} />
					{paid ? <DatePick label={t.money.paymentDate} value={paidAt} onChange={setPaidAt} /> : null}
					<TextField label={m.note} value={note} onChange={setNote} maxLength={300} />
				</>
			)}
			<Button size="lg" isDisabled={!start || !end || (!!paid && !paidAt)} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>
		</div>
	);
}
