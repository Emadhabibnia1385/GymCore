import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, EmptyState, ErrorState, Modal, Notice, OptionCards, PageSkeleton, SectionCard, StatusChip, TextAreaField } from "@nyxon/nasim";
import { useState } from "react";
import { download } from "@/shared/download";
import { fill, t } from "@/strings";
import { askHealth, cancelContract, contractPdf, type ContractRow, contractsOfQuery, type Health, healthOfQuery, reviewHealth, sendContract, templatesQuery } from "./api";
import { HealthAnswers } from "./HealthAnswers";
import { STATUS_TONES } from "./tones";

const p = t.papers;

/** In the coach's page of an athlete: their health answers and contracts. */
export function StudentPapers({ person, name }: { person: number; name: string }) {
	const queryClient = useQueryClient();
	const health = useQuery(healthOfQuery(person));
	const contracts = useQuery(contractsOfQuery(person));
	const [reviewing, setReviewing] = useState<Health | null>(null);
	const [cancelling, setCancelling] = useState<ContractRow | null>(null);
	const [isSending, setSending] = useState(false);
	const refresh = () => Promise.all([["admin", "papers"], ["admin", "waiting"]].map((queryKey) => queryClient.invalidateQueries({ queryKey })));
	const ask = useMutation({ mutationFn: () => askHealth(person), onSuccess: refresh });
	const cancel = useMutation({ mutationFn: (id: number) => cancelContract(id), onSuccess: refresh, onSettled: () => setCancelling(null) });
	if (health.isPending || contracts.isPending) return <PageSkeleton />;
	if (health.isError || contracts.isError) return <ErrorState onRetry={() => { void health.refetch(); void contracts.refetch(); }} />;
	const latest = health.data.find((form) => form.date !== null);
	const isAsked = health.data.some((form) => form.date === null);
	const error = ask.error ?? cancel.error;
	return (
		<div className="flex flex-col gap-4">
			{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
			<SectionCard title={p.health} description={latest?.date ? fill(p.answeredOn, { date: latest.date }) : undefined} actions={isAsked ? undefined : <Button size="sm" variant="secondary" isPending={ask.isPending} onPress={() => ask.mutate()}>{latest ? p.askAgain : p.ask}</Button>}>
				<div className="flex flex-col gap-3">
					{isAsked ? <Notice tone="info">{p.asked}</Notice> : null}
					{latest?.old ? <Notice tone="warning">{p.oldCoach}</Notice> : null}
					{latest ? <HealthAnswers form={latest} /> : isAsked ? null : <p className="text-muted">{p.neverAsked}</p>}
					{latest?.yes.length && !latest.review ? <div><Button size="sm" onPress={() => setReviewing(latest)}>{p.review}</Button></div> : null}
				</div>
			</SectionCard>
			<SectionCard title={p.contracts} actions={<Button size="sm" variant="secondary" onPress={() => setSending(true)}>{p.send}</Button>}>
				{contracts.data.length === 0 ? <EmptyState title={p.contractsNone} /> : (
					<ul className="flex flex-col gap-3">
						{contracts.data.map((row) => (
							<li key={row.id} className="flex flex-wrap items-center justify-between gap-3 rounded-field border border-border p-3">
								<span className="flex min-w-0 flex-col gap-1">
									<span className="flex flex-wrap items-center gap-2"><span className="font-medium">{row.title}</span><StatusChip size="sm" tone={STATUS_TONES[row.status]} label={p.status[row.status]} /></span>
									<span className="text-xs text-muted">{row.signed ?? fill(p.sentOn, { date: row.date })}</span>
								</span>
								<span className="flex gap-2">
									<Button size="sm" variant="secondary" onPress={() => download(contractPdf(row.id))}>{p.pdf}</Button>
									{row.status === "WAITING" ? <Button size="sm" variant="danger-soft" onPress={() => setCancelling(row)}>{p.cancel}</Button> : null}
								</span>
							</li>
						))}
					</ul>
				)}
			</SectionCard>
			{reviewing ? <ReviewDialog form={reviewing} onClose={() => setReviewing(null)} onSaved={async () => { await refresh(); setReviewing(null); }} /> : null}
			{isSending ? <SendDialog person={person} name={name} onClose={() => setSending(false)} onSent={async () => { await refresh(); setSending(false); }} /> : null}
			<ConfirmDialog isOpen={cancelling !== null} onOpenChange={(open) => !open && setCancelling(null)} tone="danger" title={p.cancelTitle} description={p.cancelBody} confirmLabel={p.cancel} isPending={cancel.isPending} onConfirm={() => { if (cancelling) cancel.mutate(cancelling.id); }} />
		</div>
	);
}

function ReviewDialog({ form, onClose, onSaved }: { form: Health; onClose: () => void; onSaved: () => Promise<void> }) {
	const [text, setText] = useState("");
	const save = useMutation({ mutationFn: () => reviewHealth(form.id, text.trim()), onSuccess: onSaved });
	return (
		<Modal isOpen onOpenChange={(open) => !open && onClose()} isBusy={save.isPending} title={p.review} footer={<Button isDisabled={!text.trim()} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>}>
			<div className="flex flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				<TextAreaField label={p.reviewText} description={p.reviewHint} value={text} onChange={setText} rows={3} maxLength={500} />
			</div>
		</Modal>
	);
}

function SendDialog({ person, name, onClose, onSent }: { person: number; name: string; onClose: () => void; onSent: () => Promise<void> }) {
	const templates = useQuery(templatesQuery);
	const [chosen, setChosen] = useState<string | null>(null);
	const send = useMutation({ mutationFn: () => sendContract(person, Number(chosen)), onSuccess: onSent });
	const rows = templates.data?.rows ?? [];
	return (
		<Modal isOpen onOpenChange={(open) => !open && onClose()} isBusy={send.isPending} title={fill(p.sendTitle, { name })} description={p.sendNote} footer={rows.length ? <Button isDisabled={!chosen} isPending={send.isPending} onPress={() => send.mutate()}>{p.send}</Button> : undefined}>
			<div className="flex flex-col gap-4">
				{send.isError ? <Notice tone="danger" role="alert">{send.error.message}</Notice> : null}
				{templates.isPending ? <PageSkeleton /> : rows.length ? <OptionCards label={p.sendPick} value={chosen} onChange={setChosen} options={rows.map((row) => ({ value: String(row.id), title: row.title, description: <span className="line-clamp-2">{row.body}</span> }))} /> : <EmptyState title={p.templatesNone} description={p.templatesNoneHint} action={{ label: p.makeFirst, href: "/papers" }} />}
			</div>
		</Modal>
	);
}
