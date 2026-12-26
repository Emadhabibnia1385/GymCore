import { Button, ConfirmDialog, Modal, Notice, RowActions, StatusChip, UsageBar } from "@nyxon/nasim";
import { useState } from "react";
import MinusIcon from "~icons/solar/minus-circle-linear";
import PlusIcon from "~icons/solar/add-circle-linear";
import { FigureField } from "@/shared/FigureField";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import type { Habit } from "./api";

const h = t.habits;
/** One press adds a glass, five minutes, or a tenth of the steps. */
const stepOf = ({ target }: Habit) => (target >= 1000 ? 1000 : target >= 20 ? 5 : 1);

type Props = { habit: Habit; amount: number; onLog?: (amount: number) => void; onRemove?: () => void };

export function HabitCard({ habit, amount, onLog, onRemove }: Props) {
	const [open, setOpen] = useState<"write" | "remove" | null>(null);
	const step = stepOf(habit);
	const isDone = amount >= habit.target;
	const words = { title: habit.title };
	const isTick = habit.target === 1;
	const clamp = (value: number) => Math.max(0, Math.min(habit.most, value));
	return (
		<li className="flex flex-col gap-3 rounded-2xl border border-border bg-surface p-4">
			<div className="flex items-start justify-between gap-2">
				<span className="flex min-w-0 flex-wrap items-center gap-2">
					<span className="font-semibold">{habit.title}</span>
					{habit.by_coach ? <StatusChip size="sm" tone="info" label={h.byCoach} /> : null}
				</span>
				{onLog || onRemove ? <RowActions label={habit.title} items={[...(onLog && !isTick ? [{ id: "write", label: h.write }] : []), ...(onRemove ? [{ id: "remove", label: h.remove, tone: "danger" as const }] : [])]} onAction={(id) => setOpen(id as typeof open)} /> : null}
			</div>
			<UsageBar warningAt={101} dangerAt={1_000_000} size="compact" label={habit.title} used={Math.min(amount, habit.target)} total={habit.target} valueText={fill(h.of, { n: formatNumber(amount), total: formatNumber(habit.target), unit: habit.unit ?? "" }).trim()} />
			<div className="flex items-center justify-between gap-3">
				<span className="text-sm font-medium text-accent">{isDone ? h.all : null}</span>
				{!onLog ? null : isTick ? (
					<Button variant={isDone ? "secondary" : "primary"} aria-pressed={isDone} onPress={() => onLog(isDone ? 0 : 1)}>{isDone ? h.undo : t.training.done}</Button>
				) : (
					<span className="flex gap-2">
						<Button isIconOnly variant="secondary" className="size-11" aria-label={fill(h.minus, { ...words, n: formatNumber(step) })} isDisabled={amount === 0} onPress={() => onLog(clamp(amount - step))}><MinusIcon /></Button>
						<Button isIconOnly className="size-11" aria-label={fill(h.plus, { ...words, n: formatNumber(step) })} isDisabled={amount >= habit.most} onPress={() => onLog(clamp(amount + step))}><PlusIcon /></Button>
					</span>
				)}
			</div>
			{open === "write" && onLog ? <WriteDialog habit={habit} amount={amount} onClose={() => setOpen(null)} onSave={(value) => { onLog(value); setOpen(null); }} /> : null}
			<ConfirmDialog isOpen={open === "remove"} onOpenChange={(isOpen) => !isOpen && setOpen(null)} tone="danger" title={fill(h.removeTitle, words)} description={h.removeBody} confirmLabel={h.remove} onConfirm={() => { setOpen(null); onRemove?.(); }} />
		</li>
	);
}

function WriteDialog({ habit, amount, onClose, onSave }: { habit: Habit; amount: number; onClose: () => void; onSave: (value: number) => void }) {
	const [value, setValue] = useState<number | null>(amount || null);
	const isGood = value !== null && value >= 0 && value <= habit.most;
	return (
		<Modal isOpen size="sm" onOpenChange={(open) => !open && onClose()} title={fill(h.writeTitle, { title: habit.title })} footer={<Button isDisabled={!isGood} onPress={() => onSave(value ?? 0)}>{t.common.save}</Button>}>
			<FigureField label={habit.unit ?? habit.title} value={value} onChange={setValue} min={0} max={habit.most} />
		</Modal>
	);
}

/** Wraps a failed save in words. */
export const Failed = ({ error }: { error: Error | null }) => (error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null);
