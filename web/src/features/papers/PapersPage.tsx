import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, EmptyState, ErrorState, LinkList, Modal, Notice, PageHeader, PageSkeleton, SectionCard, TextAreaField, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { fill, t } from "@/strings";
import { boardQuery, removeTemplate, saveTemplate, type Template, templatesQuery, unsignedQuery, type Waiting } from "./api";

const p = t.papers;
const link = (row: Waiting, description: string) => ({ id: `${row.person_id}-${row.title}`, label: row.student, description, href: `/students/${row.person_id}?tab=papers` });

/** The coach's side: whose answers to read, who has not answered or signed, and the contract texts. */
export function PapersPage() {
	const board = useQuery(boardQuery);
	const unsigned = useQuery(unsignedQuery);
	if (board.isPending || unsigned.isPending) return <PageSkeleton />;
	if (board.isError || unsigned.isError) return <ErrorState as="h1" onRetry={() => { void board.refetch(); void unsigned.refetch(); }} />;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={p.title} description={p.hintCoach} />
			<SectionCard title={p.toReview} description={p.toReviewHint}>
				<LinkList aria-label={p.toReview} emptyText={p.toReviewNone} items={board.data.to_review.map((row) => link(row, row.title))} />
			</SectionCard>
			<div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
				<SectionCard title={p.stillWaiting}><LinkList aria-label={p.stillWaiting} emptyText={p.stillWaitingNone} items={board.data.unanswered.map((row) => link(row, fill(p.askedOn, { date: row.title })))} /></SectionCard>
				<SectionCard title={p.unsigned}><LinkList aria-label={p.unsigned} emptyText={p.unsignedNone} items={unsigned.data.map((row) => link(row, row.title))} /></SectionCard>
			</div>
			<TemplatesCard />
		</div>
	);
}

type Draft = Omit<Template, "id"> & { id: number | null };

function TemplatesCard() {
	const queryClient = useQueryClient();
	const { data } = useQuery(templatesQuery);
	const [draft, setDraft] = useState<Draft | null>(null);
	const [removing, setRemoving] = useState<Template | null>(null);
	const remove = useMutation({ mutationFn: (id: number) => removeTemplate(id), onSuccess: () => queryClient.invalidateQueries({ queryKey: templatesQuery.queryKey }), onSettled: () => setRemoving(null) });
	const start = data ? () => setDraft({ id: null, ...data.sample }) : undefined;
	return (
		<SectionCard title={p.templates} description={p.templatesHint} actions={data?.rows.length ? <Button size="sm" onPress={() => setDraft({ id: null, title: "", body: "" })}>{p.newTemplate}</Button> : undefined}>
			{remove.isError ? <Notice tone="danger" role="alert">{remove.error.message}</Notice> : null}
			{data?.rows.length === 0 ? <EmptyState title={p.templatesNone} description={p.templatesNoneHint} action={start ? { label: p.fromSample, onPress: start } : undefined} /> : (
				<ul className="flex flex-col gap-3">
					{data?.rows.map((row) => (
						<li key={row.id} className="flex flex-wrap items-center justify-between gap-3 rounded-field border border-border p-3">
							<span className="flex min-w-0 flex-1 basis-60 flex-col"><span className="font-medium">{row.title}</span><span className="line-clamp-2 text-sm text-muted">{row.body}</span></span>
							<span className="flex gap-2"><Button size="sm" variant="secondary" onPress={() => setDraft(row)}>{t.common.edit}</Button><Button size="sm" variant="danger-soft" onPress={() => setRemoving(row)}>{p.removeTemplate}</Button></span>
						</li>
					))}
				</ul>
			)}
			{draft && data ? <TemplateDialog draft={draft} marks={data.marks} onClose={() => setDraft(null)} /> : null}
			<ConfirmDialog isOpen={removing !== null} onOpenChange={(open) => !open && setRemoving(null)} tone="danger" title={p.removeTemplateTitle} description={p.removeTemplateBody} confirmLabel={p.removeTemplate} isPending={remove.isPending} onConfirm={() => { if (removing) remove.mutate(removing.id); }} />
		</SectionCard>
	);
}

function TemplateDialog({ draft, marks, onClose }: { draft: Draft; marks: string; onClose: () => void }) {
	const queryClient = useQueryClient();
	const [title, setTitle] = useState(draft.title);
	const [body, setBody] = useState(draft.body);
	const save = useMutation({
		mutationFn: () => saveTemplate(draft.id, { title: title.trim(), body: body.trim() }),
		onSuccess: (rows) => { queryClient.setQueryData(templatesQuery.queryKey, rows); onClose(); },
	});
	return (
		<Modal isOpen size="lg" isDismissable={false} isBusy={save.isPending} onOpenChange={(open) => !open && onClose()} title={draft.id === null ? p.newTemplate : p.editTemplate} footer={<Button isDisabled={!title.trim() || !body.trim()} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>}>
			<div className="flex flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				<TextField label={p.templateTitle} value={title} onChange={setTitle} maxLength={120} isRequired />
				<TextAreaField label={p.templateBody} description={marks} value={body} onChange={setBody} rows={14} maxLength={20_000} />
			</div>
		</Modal>
	);
}
