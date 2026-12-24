import { useMutation } from "@tanstack/react-query";
import { Button, DateField, Modal, Notice, NumberField } from "@nyxon/nasim";
import { useState } from "react";
import { isoDay } from "@/shared/DatePick";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { RecordBody } from "./api";
import { oneRm } from "./oneRm";

const r = t.workouts.record;

/** What was lifted, and for how many repetitions; the 1RM it means shows before saving. */
export function RecordDialog({ exercise, save, onClose }: { exercise: { id: number; name: string }; save: (body: RecordBody) => Promise<unknown>; onClose: () => void }) {
	const [weight, setWeight] = useState<number | undefined>();
	const [reps, setReps] = useState<number | undefined>();
	const [date, setDate] = useState(isoDay(0));
	const store = useMutation({ mutationFn: () => save({ exercise_id: exercise.id, weight: weight!, reps: reps!, recorded_on: date }), onSuccess: onClose });
	const ready = !!weight && !!reps;
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={fill(r.title, { name: exercise.name })} description={r.hint} isBusy={store.isPending} footer={<Button isDisabled={!ready} isPending={store.isPending} onPress={() => store.mutate()}>{t.common.save}</Button>}>
			<div className="flex flex-col gap-4">
				{store.isError ? <Notice tone="danger" role="alert">{store.error.message}</Notice> : null}
				<div className="grid grid-cols-2 gap-4">
					<NumberField label={r.weight} value={weight} onChange={setWeight} minValue={0} maxValue={1000} formatOptions={{ maximumFractionDigits: 2 }} reportWhileTyping hideSteppers />
					<NumberField label={r.reps} value={reps} onChange={setReps} minValue={1} maxValue={30} reportWhileTyping hideSteppers />
				</div>
				<DateField label={r.date} value={date} maxValue={isoDay(0)} onChange={(value) => setDate(value || date)} />
				<p aria-live="polite" className="text-sm text-muted">{ready ? fill(r.result, { kg: formatNumber(Math.round(oneRm(weight, reps) * 10) / 10) }) : r.formula}</p>
			</div>
		</Modal>
	);
}
