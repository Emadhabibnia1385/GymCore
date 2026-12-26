import { useMutation, useQuery } from "@tanstack/react-query";
import { Button, Modal, OptionCards, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { FigureField } from "@/shared/FigureField";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { addHabit, type Habit, type Habits, type Kind, presetsQuery } from "./api";
import { Failed } from "./HabitCard";

const h = t.habits;
const CUSTOM_MOST = 1000;

export function HabitForm({ person, taken, onClose, onSaved }: { person?: number; taken: Habit[]; onClose: () => void; onSaved: (habits: Habits) => void }) {
	const presets = (useQuery(presetsQuery).data ?? []).filter((one) => !taken.some((habit) => habit.kind === one.kind));
	const [kind, setKind] = useState<Kind | null>(null);
	const [target, setTarget] = useState<number | null>(null);
	const [title, setTitle] = useState("");
	const [unit, setUnit] = useState("");
	const preset = presets.find((one) => one.kind === kind);
	const most = preset?.most ?? CUSTOM_MOST;
	const isCustom = kind === "CUSTOM";
	const save = useMutation({
		mutationFn: () => addHabit({ kind: kind ?? "CUSTOM", target, title: isCustom ? title.trim() : null, unit: isCustom ? unit.trim() || null : null }, person),
		onSuccess: onSaved,
	});
	const isReady = kind !== null && target !== null && target >= 1 && target <= most && (!isCustom || title.trim() !== "");
	return (
		<Modal isOpen onOpenChange={(open) => !open && onClose()} isBusy={save.isPending} title={person ? h.give : h.add} footer={<Button isDisabled={!isReady} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>}>
			<div className="flex flex-col gap-4">
				<Failed error={save.error} />
				<OptionCards
					label={h.kind}
					value={kind}
					onChange={(value) => { setKind(value as Kind); setTarget(presets.find((one) => one.kind === value)?.target ?? 1); }}
					options={[...presets.map((one) => ({ value: one.kind, title: one.title, meta: fill(h.goalOf, { n: formatNumber(one.target), unit: one.unit }) })), { value: "CUSTOM", title: h.custom }]}
				/>
				{isCustom ? <><TextField label={h.customTitle} value={title} onChange={setTitle} maxLength={80} isRequired /><TextField label={h.customUnit} value={unit} onChange={setUnit} maxLength={20} /></> : null}
				{kind ? <FigureField label={preset ? fill(h.targetOf, { unit: preset.unit }) : h.target} value={target} onChange={setTarget} min={1} max={most} /> : null}
			</div>
		</Modal>
	);
}
