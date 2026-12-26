import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Button, Collapsible, ConfirmDialog, Notice, SectionCard, StatusChip, TextAreaField } from "@nyxon/nasim";
import { useState } from "react";
import { t } from "@/strings";
import { type Analysis, deleteAnalysis, shareAnalysis, writeAnalysis } from "./api";

const a = t.progress.analysis;

/** The coach asks for an analysis, reads it, and decides what the student sees. */
export function AnalysisCard({ person, analyses, isReady }: { person: number; analyses: Analysis[]; isReady: boolean }) {
	const queryClient = useQueryClient();
	const refresh = () => queryClient.invalidateQueries({ queryKey: ["admin", "body", person] });
	const write = useMutation({ mutationFn: () => writeAnalysis(person), onSuccess: refresh });
	const [newest, ...older] = analyses;
	return (
		<SectionCard title={a.title} description={a.hint} actions={<Button size="sm" isDisabled={!isReady} isPending={write.isPending} onPress={() => write.mutate()}>{newest ? a.again : a.write}</Button>}>
			<div className="flex flex-col gap-4">
				{write.isError ? <Notice tone="danger" role="alert">{write.error.message}</Notice> : null}
				{write.isPending ? <p role="status" className="text-sm text-muted">{a.writing}</p> : null}
				{!isReady ? <Notice tone="info">{a.off}</Notice> : !newest && !write.isPending ? <p className="text-sm text-muted">{a.none}</p> : null}
				{newest ? <Written key={newest.id} row={newest} onChange={refresh} /> : null}
				{older.length > 0 ? (
					<Collapsible title={a.older}>
						<div className="flex flex-col gap-4">{older.map((row) => <Written key={row.id} row={row} onChange={refresh} />)}</div>
					</Collapsible>
				) : null}
			</div>
		</SectionCard>
	);
}

function Written({ row, onChange }: { row: Analysis; onChange: () => Promise<unknown> }) {
	const [text, setText] = useState(row.student_text);
	const [asking, setAsking] = useState(false);
	const share = useMutation({ mutationFn: () => shareAnalysis(row.id, text), onSuccess: onChange });
	const remove = useMutation({ mutationFn: () => deleteAnalysis(row.id), onSuccess: onChange, onError: () => setAsking(false) });
	const error = share.error ?? remove.error;
	return (
		<article className="flex flex-col gap-4 rounded-field border border-border p-4">
			<div className="flex items-center justify-between gap-2">
				<h3 className="font-semibold tabular-nums">{row.date}</h3>
				<StatusChip size="sm" tone={row.is_shared ? "success" : "neutral"} label={row.is_shared ? a.shared : a.draft} />
			</div>
			{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
			<div className="flex flex-col gap-1">
				<h4 className="text-sm font-medium text-muted">{a.coach}</h4>
				<p className="whitespace-pre-line leading-7">{row.coach_text}</p>
			</div>
			<TextAreaField label={a.student} description={a.studentHint} value={text} onChange={setText} rows={6} maxLength={3000} />
			<div className="flex flex-wrap gap-2">
				<Button size="sm" isDisabled={!text.trim() || (row.is_shared && text === row.student_text)} isPending={share.isPending} onPress={() => share.mutate()}>{row.is_shared ? a.shareAgain : a.share}</Button>
				<Button size="sm" variant="danger-soft" onPress={() => setAsking(true)}>{a.remove}</Button>
			</div>
			<ConfirmDialog isOpen={asking} onOpenChange={setAsking} tone="danger" title={a.removeTitle} description={a.removeBody} confirmLabel={t.manage.deleteGo} isPending={remove.isPending} onConfirm={() => remove.mutate()} />
		</article>
	);
}

/** What the coach sent the student, newest open. */
export function MyAnalyses({ analyses }: { analyses: Analysis[] }) {
	const [newest, ...older] = analyses;
	if (!newest) return null;
	const words = (row: Analysis) => <p className="whitespace-pre-line leading-7">{row.student_text}</p>;
	return (
		<SectionCard title={a.mine} description={newest.date}>
			<div className="flex flex-col gap-4">
				{words(newest)}
				<p className="text-xs text-muted">{a.label}</p>
				{older.map((row) => <Collapsible key={row.id} title={row.date}>{words(row)}</Collapsible>)}
			</div>
		</SectionCard>
	);
}
