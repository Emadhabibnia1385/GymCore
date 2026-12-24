import { Button, RowActions, SearchPicker, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { SET_FIELDS, type Exercise, type ExerciseRecord, type SetField, type SetLine } from "./api";
import { type DraftItem, itemName } from "./draft";
import { ExercisePicture } from "./ExercisePicture";
import { maxesOf, weightFor } from "./oneRm";
import { VideoLink } from "./VideoLink";

const b = t.workouts.build;
const r = t.workouts.record;
const LABEL: Record<SetField, string> = { sets: b.sets, reps: b.reps, intensity: b.intensity, weight: b.weight, tempo: b.tempo, rest: b.restSet };
const MAX_SETS = 10;
const BLANK: SetLine = { sets: null, reps: null, intensity: null, weight: null, tempo: null, rest: null };

export type ExerciseOption = { id: string; label: string; image: string | undefined };

type Props = {
	item: DraftItem;
	number: number;
	isFirst: boolean;
	isLast: boolean;
	exercises: ExerciseOption[];
	byId: Map<number, Exercise>;
	/** The student's newest record of each exercise. */
	records: Map<number, ExerciseRecord>;
	onRecord: (exercise: Exercise) => void;
	onChange: (item: DraftItem) => void;
	onMove: (step: -1 | 1) => void;
	onCopy: () => void;
	onRemove: () => void;
};

/** One exercise of the program: its picture, its figures, and everything that can be done to it. */
export function ItemEditor({ item, number, isFirst, isLast, exercises, byId, records, onRecord, onChange, onMove, onCopy, onRemove }: Props) {
	const [pairing, setPairing] = useState(false);
	const [more, setMore] = useState(Boolean(item.note || item.one_rm));
	const timed = item.section === "WARMUP" || item.section === "CARDIO";
	const set = (patch: Partial<DraftItem>) => onChange({ ...item, ...patch });
	const name = itemName(item) || b.cardioName;
	const act = (id: string) => {
		if (id === "up") onMove(-1);
		else if (id === "down") onMove(1);
		else if (id === "copy") onCopy();
		else if (id === "pair") setPairing(true);
		else if (id === "unpair") set({ pair: null, pair_amount: null });
		else onRemove();
	};
	return (
		<li className="flex flex-col gap-4 rounded-2xl border border-border bg-surface p-4">
			<div className="flex items-start gap-3">
				<span className="flex size-7 shrink-0 items-center justify-center rounded-field bg-accent text-sm font-bold text-accent-foreground tabular-nums">{formatNumber(number)}</span>
				<div className="flex min-w-0 flex-1 flex-wrap items-center gap-3">
					{item.exercise ? <ExercisePicture exercise={item.exercise} size="md" /> : null}
					{item.exercise ? <VideoLink name={item.exercise.name} /> : (
						<div className="min-w-0 flex-1"><TextField label={b.cardioName} value={item.name ?? ""} onChange={(value) => set({ name: value })} maxLength={150} isRequired /></div>
					)}
					{item.pair ? (
						<>
							<span className="text-sm text-muted">{b.supersetMark}</span>
							<ExercisePicture exercise={item.pair} size="md" />
							<VideoLink name={item.pair.name} />
						</>
					) : null}
				</div>
				<RowActions
					label={fill(t.workouts.actionsOf, { name })}
					items={[
						...(isFirst ? [] : [{ id: "up", label: b.up }]),
						...(isLast ? [] : [{ id: "down", label: b.down }]),
						{ id: "copy", label: b.duplicate },
						...(item.exercise ? [item.pair ? { id: "unpair", label: b.supersetRemove } : { id: "pair", label: b.superset }] : []),
						{ id: "remove", label: b.remove, tone: "danger" as const },
					]}
					onAction={act}
				/>
			</div>
			{pairing ? (
				<SearchPicker
					label={b.supersetPick}
					placeholder={b.addHint}
					items={exercises}
					exclude={item.exercise ? [String(item.exercise.id)] : []}
					onPick={(row) => {
						set({ pair: byId.get(Number(row.id)) ?? null });
						setPairing(false);
					}}
				/>
			) : null}
			{timed ? (
				<div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
					<TextField label={b.minutes} value={item.amount ?? ""} onChange={(value) => set({ amount: value })} maxLength={60} />
					{item.pair ? <TextField label={b.pairMinutes} value={item.pair_amount ?? ""} onChange={(value) => set({ pair_amount: value })} maxLength={60} /> : null}
					<TextField label={b.speed} value={item.speed ?? ""} onChange={(value) => set({ speed: value })} maxLength={60} />
				</div>
			) : (
				<>
					<ul className="flex flex-col gap-1 text-sm">
						{[item.exercise, item.pair].filter((one): one is Exercise => one !== null).map((one) => <RecordLine key={one.id} exercise={one} named={item.pair !== null} record={records.get(one.id)} onRecord={() => onRecord(one)} />)}
					</ul>
					<Sets sets={item.sets} maxes={maxesOf(item, new Map([...records].map(([id, row]) => [id, row.one_rm])))} onChange={(sets) => set({ sets })} />
				</>
			)}
			<div className="flex flex-wrap gap-2">
				{!timed && item.sets.length < MAX_SETS ? <Button size="sm" variant="secondary" onPress={() => set({ sets: [...item.sets, { ...(item.sets.at(-1) ?? BLANK) }] })}>{b.addSet}</Button> : null}
				<Button size="sm" variant="ghost" aria-expanded={more} onPress={() => setMore(!more)}>{more ? b.less : timed ? b.itemNote : b.more}</Button>
			</div>
			{more ? (
				<div className="flex flex-col gap-3">
					{timed ? null : <div className="sm:w-80"><TextField label={b.oneRm} description={r.typed} value={item.one_rm ?? ""} onChange={(value) => set({ one_rm: value })} maxLength={60} /></div>}
					<TextAreaField label={b.itemNote} value={item.note ?? ""} onChange={(value) => set({ note: value })} rows={2} maxLength={1500} />
				</div>
			) : null}
		</li>
	);
}

function RecordLine({ exercise, named, record, onRecord }: { exercise: Exercise; named: boolean; record: ExerciseRecord | undefined; onRecord: () => void }) {
	return (
		<li className="flex flex-wrap items-center gap-x-3 gap-y-1">
			{named ? <bdi className="font-medium">{exercise.name}</bdi> : null}
			<span className="text-muted">{record ? fill(r.known, { max: formatNumber(record.one_rm), kg: formatNumber(record.weight), reps: formatNumber(record.reps), date: record.date }) : r.unknown}</span>
			<Button size="sm" variant="ghost" aria-label={fill(r.title, { name: exercise.name })} onPress={onRecord}>{record ? r.again : r.add}</Button>
		</li>
	);
}

/** A weight left empty is worked out from the intensity and the 1RM; the box shows it, faint, and stays the coach's to overwrite. */
function Sets({ sets, maxes, onChange }: { sets: SetLine[]; maxes: (number | null)[]; onChange: (sets: SetLine[]) => void }) {
	return (
		<div className="flex flex-col gap-3">
			{sets.map((line, index) => (
				// biome-ignore lint/suspicious/noArrayIndexKey: a line has no identity of its own
				<div key={index} className="flex items-end gap-2">
					<div className="grid min-w-0 flex-1 grid-cols-3 gap-2 lg:grid-cols-6">
						{SET_FIELDS.map((field) => (
							<TextField key={field} placeholder={field === "weight" ? (weightFor(line.intensity, maxes) ?? undefined) : undefined} className={index > 0 ? "[&_label]:sr-only" : undefined} label={sets.length > 1 && index > 0 ? fill(b.setOf, { field: LABEL[field], n: formatNumber(index + 1) }) : LABEL[field]} value={line[field] ?? ""} onChange={(value) => onChange(sets.map((one, n) => (n === index ? { ...one, [field]: value } : one)))} maxLength={60} />
						))}
					</div>
					{sets.length > 1 ? <Button isIconOnly variant="ghost" aria-label={fill(b.removeSet, { n: formatNumber(index + 1) })} onPress={() => onChange(sets.filter((_, n) => n !== index))}><span aria-hidden>✕</span></Button> : null}
				</div>
			))}
			{sets.some((line) => !line.weight?.trim() && weightFor(line.intensity, maxes)) ? <p className="text-xs text-muted">{r.auto}</p> : null}
		</div>
	);
}
