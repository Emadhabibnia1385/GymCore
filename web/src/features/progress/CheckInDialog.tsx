import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Collapsible, FilterChips, Modal, Notice, NumberField, TextAreaField, Wizard } from "@nyxon/nasim";
import { useState } from "react";
import { type Size, type Sizes, unitOf } from "@/features/body/api";
import { PhotoSlot } from "@/features/body/BodyTab";
import type { CheckIn as WeeklyCheckIn } from "@/features/checkins/api";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { type Scores, SCORES, sendCheckIn, setMyPhoto, type Words, WORDS } from "./api";

const s = t.progress.send;
const MAIN: Size[] = ["weight", "waist", "abdomen", "hip", "chest", "biceps", "thigh", "neck"];
const MORE: Size[] = ["shoulder", "forearm", "wrist", "calf", "body_fat"];
const MARKS = [1, 2, 3, 4, 5].map((n) => ({ value: String(n), label: formatNumber(n) }));

// The week asks for stress, where 5 is a lot; the month asks for calm, where 5 is the best.
const scoresOf = (week: WeeklyCheckIn | null): Scores => ({ training: week?.training ?? null, nutrition: week?.food ?? null, sleep: week?.sleep ?? null, energy: week?.energy ?? null, calm: week ? 6 - week.stress : null });

/** The month's report in four short steps; nothing is sent before the last one. */
export function CheckInDialog({ week, onClose }: { /** This week's check-in: what it says is not asked again. */ week: WeeklyCheckIn | null; onClose: () => void }) {
	const queryClient = useQueryClient();
	const [sizes, setSizes] = useState<Partial<Sizes>>(week?.weight ? { weight: week.weight } : {});
	const [files, setFiles] = useState<Record<number, File>>({});
	const [scores, setScores] = useState<Scores>(scoresOf(week));
	const [words, setWords] = useState<Words>({ win: null, obstacle: null, pain: null, question: null });
	const [isMissing, setMissing] = useState(false);
	const send = useMutation({
		mutationFn: async () => {
			// Sent again the same day it replaces itself, so a photo that failed is safe to retry.
			const saved = await sendCheckIn({ ...words, sizes, scores });
			try {
				for (const [slot, file] of Object.entries(files)) await setMyPhoto(saved.measurement_id!, Number(slot), file);
			} catch (error) {
				throw new Error(fill(s.photoFailed, { error: (error as Error).message }));
			}
		},
		onSuccess: async () => { await queryClient.invalidateQueries({ queryKey: ["me"] }); onClose(); },
	});
	const hasSize = Object.values(sizes).some((value) => value != null);
	const sizeField = (size: Size) => (
		<NumberField key={size} label={`${t.body.fields[size]} (${unitOf(size)})`} value={sizes[size] ?? undefined} onChange={(value) => { setMissing(false); setSizes((now) => ({ ...now, [size]: value ?? null })); }} reportWhileTyping formatOptions={{ maximumFractionDigits: 2 }} hideSteppers />
	);
	const steps = [
		{
			title: s.steps[0]!,
			validate: () => { setMissing(!hasSize); return hasSize; },
			content: (
				<div className="flex flex-col gap-4">
					{week?.weight ? <Notice tone="info">{s.weekWeight}</Notice> : null}
					<p className="text-sm text-muted">{s.sizesHint}</p>
					<Collapsible title={s.howTitle}><ul className="flex list-disc flex-col gap-2 ps-5 text-sm">{s.how.map((line) => <li key={line}>{line}</li>)}</ul></Collapsible>
					{isMissing ? <Notice tone="danger" role="alert">{s.sizesNeeded}</Notice> : null}
					<div className="grid grid-cols-2 gap-3">{MAIN.map(sizeField)}</div>
					<Collapsible title={s.more}><div className="grid grid-cols-2 gap-3">{MORE.map(sizeField)}</div></Collapsible>
				</div>
			),
		},
		{
			title: s.steps[1]!,
			content: (
				<div className="flex flex-col gap-4">
					<p className="text-sm text-muted">{s.photosHint}</p>
					<div className="grid grid-cols-3 gap-3">{[1, 2, 3].map((slot) => <PhotoSlot key={slot} slot={slot} name={s.poses[slot - 1]} file={files[slot]} src={null} onPick={(file) => setFiles((now) => ({ ...now, [slot]: file }))} />)}</div>
				</div>
			),
		},
		{
			title: s.steps[2]!,
			content: (
				<div className="flex flex-col gap-4">
					{week ? <Notice tone="info">{s.weekScores}</Notice> : null}
					<p className="text-sm text-muted">{s.scoresHint}</p>
					{SCORES.map((score) => (
						<div key={score} className="flex flex-col gap-2">
							<span className="text-sm font-medium">{t.progress.scores[score]}</span>
							<FilterChips label={t.progress.scores[score]} value={scores[score] === null ? "" : String(scores[score])} onChange={(value) => setScores((now) => ({ ...now, [score]: Number(value) }))} options={MARKS} />
						</div>
					))}
				</div>
			),
		},
		{
			title: s.steps[3]!,
			content: (
				<div className="flex flex-col gap-4">
					{WORDS.map((word) => <TextAreaField key={word} label={s.words[word]} value={words[word] ?? ""} onChange={(value) => setWords((now) => ({ ...now, [word]: value }))} rows={2} maxLength={word === "question" ? 1000 : 500} />)}
					{send.isError ? <Notice tone="danger" role="alert">{send.error.message}</Notice> : null}
				</div>
			),
		},
	];
	return (
		<Modal size="lg" isOpen isDismissable={false} onOpenChange={(isOpen) => !isOpen && onClose()} title={s.open} isBusy={send.isPending}>
			<Wizard steps={steps} finishLabel={s.finish} onFinish={() => send.mutateAsync().catch(() => undefined)} onCancel={onClose} />
		</Modal>
	);
}
