import { useMutation } from "@tanstack/react-query";
import { Button, Modal, Notice, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { DatePick, isoDay } from "@/shared/DatePick";
import { FigureField } from "@/shared/FigureField";
import { t } from "@/strings";
import { type ClassBody, type GroupClass, saveClass } from "./api";

const g = t.groupClasses;
type Draft = Omit<ClassBody, "minutes" | "capacity" | "cancel_hours"> & Record<"minutes" | "capacity" | "cancel_hours" | "weeks", number | null>;

const LIMITS = { minutes: [10, 300], capacity: [1, 500], cancel_hours: [0, 72], weeks: [1, 26] } as const;

export function ClassForm({ row, onClose, onSaved }: { row: GroupClass | null; onClose: () => void; onSaved: () => Promise<void> }) {
	const [draft, setDraft] = useState<Draft>(row ? { title: row.title, day: row.iso, start: row.start, minutes: row.minutes, capacity: row.capacity, cancel_hours: row.cancel_hours, place: row.place, note: row.note, weeks: 1 } : { title: "", day: isoDay(1), start: "", minutes: 60, capacity: 10, cancel_hours: 3, place: null, note: null, weeks: 1 });
	const change = (next: Partial<Draft>) => setDraft((now) => ({ ...now, ...next }));
	const numbers = (Object.keys(LIMITS) as (keyof typeof LIMITS)[]).every((key) => { const value = draft[key]; return value !== null && value >= LIMITS[key][0] && value <= LIMITS[key][1]; });
	const save = useMutation({
		mutationFn: (): Promise<unknown> => {
			const { weeks, minutes, capacity, cancel_hours, ...rest } = draft;
			return saveClass(row?.id ?? null, { ...rest, title: draft.title.trim(), minutes: minutes ?? 0, capacity: capacity ?? 0, cancel_hours: cancel_hours ?? 0 }, weeks ?? 1);
		},
		onSuccess: onSaved,
	});
	return (
		<Modal isOpen isDismissable={false} isBusy={save.isPending} onOpenChange={(open) => !open && onClose()} title={row ? g.editClass : g.newClass} footer={<Button isDisabled={!draft.title.trim() || !draft.day || !draft.start.trim() || !numbers} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>}>
			<div className="flex flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				<TextField label={g.titleField} value={draft.title} onChange={(title) => change({ title })} maxLength={80} isRequired />
				<div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
					<DatePick label={g.day} value={draft.day} onChange={(day) => change({ day })} shortcuts={false} />
					<TextField label={g.start} type="time" dir="ltr" value={draft.start} onChange={(start) => change({ start })} isRequired />
					<FigureField label={g.minutes} value={draft.minutes} onChange={(minutes) => change({ minutes })} min={10} max={300} />
					<FigureField label={g.capacity} value={draft.capacity} onChange={(capacity) => change({ capacity })} min={1} max={500} />
				</div>
				{row ? null : <FigureField label={`${g.weeks} (${g.weeksHint})`} value={draft.weeks} onChange={(weeks) => change({ weeks })} min={1} max={26} />}
				<FigureField label={g.cancelHours} value={draft.cancel_hours} onChange={(cancel_hours) => change({ cancel_hours })} min={0} max={72} />
				<TextField label={g.place} value={draft.place ?? ""} onChange={(place) => change({ place: place || null })} maxLength={120} />
				<TextAreaField label={g.note} value={draft.note ?? ""} onChange={(note) => change({ note: note || null })} rows={2} maxLength={500} />
			</div>
		</Modal>
	);
}
