import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BottomSheet, Button, CopyField, EmptyState, ErrorState, Notice, PageHeader, PageSkeleton, SectionCard, StaticTable, StatusChip } from "@nyxon/nasim";
import { useState } from "react";
import { type PayFor, PayOnline } from "@/features/selling";
import { OrdersCard } from "@/features/site";
import { AmountField } from "@/shared/AmountField";
import { FilePick } from "@/shared/FilePick";
import { formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { type MyPayments, myPaymentsQuery, sendReceipt } from "./api";
import { RECEIPT_TONE } from "./tone";

const p = t.pay;
type Target = { course: number; title: string; amount: number; next: boolean };

/** What the student owes, the card to pay, and the receipts sent for it. */
export function PaymentsPage() {
	const { data, isPending, isError, refetch } = useQuery(myPaymentsQuery);
	const [target, setTarget] = useState<Target | null>(null);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	const waits = (course: number, next: boolean) => data.receipts.some((row) => row.status === "WAITING" && row.course_id === course && row.for_next === next);
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={p.title} description={data.online ? t.gateway.payHint : p.hint} />
			{data.card ? <div className="max-w-md"><CopyField label={p.card} value={data.card} /></div> : data.online ? null : <Notice tone="info">{p.noCard}</Notice>}
			<OrdersCard />
			<div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
				<SectionCard title={p.debts}>
					{data.debts.length === 0 ? <EmptyState title={p.debtsNone} /> : (
						<ul className="flex flex-col gap-3">
							{data.debts.map((row) => (
								<Due key={row.course_id} title={row.title} detail={`${row.start} · ${fill(p.debtOf, { paid: formatToman(row.paid), total: formatToman(row.total) })}`} amount={row.left} waiting={waits(row.course_id, false)} online={data.online ? { purpose: "COURSE", id: row.course_id } : null} onSend={() => setTarget({ course: row.course_id, title: row.title, amount: row.left, next: false })} />
							))}
						</ul>
					)}
				</SectionCard>
				{data.next.length ? (
					<SectionCard title={p.next}>
						<ul className="flex flex-col gap-3">
							{data.next.map((row) => (
								<Due key={row.course_id} title={row.title} detail={row.ends ? fill(p.nextEnds, { date: row.ends }) : undefined} amount={row.amount} waiting={waits(row.course_id, true)} online={data.online ? { purpose: "NEXT", id: row.course_id } : null} onSend={() => setTarget({ course: row.course_id, title: `${row.title} · ${p.next}`, amount: row.amount ?? 0, next: true })} />
							))}
						</ul>
					</SectionCard>
				) : null}
				<SectionCard title={p.receipts}><Receipts rows={data.receipts} /></SectionCard>
				<SectionCard title={p.paid}>
					{data.paid.length === 0 ? <EmptyState title={p.paidNone} /> : (
						<StaticTable caption={p.paid} columns={[p.date, p.course, p.sum]} rows={data.paid.map((row) => ({ id: String(row.id), cells: [row.date, row.title, formatToman(row.amount)] }))} />
					)}
				</SectionCard>
			</div>
			<BottomSheet isOpen={target !== null} onOpenChange={(open) => !open && setTarget(null)} title={target ? fill(p.sendFor, { title: target.title }) : ""}>
				{target ? <SendForm key={`${target.course}-${target.next}`} target={target} card={data.card} onDone={() => setTarget(null)} /> : null}
			</BottomSheet>
		</div>
	);
}

function Due({ title, detail, amount, waiting, online, onSend }: { title: string; detail?: string; amount: number | null; waiting: boolean; online: PayFor | null; onSend: () => void }) {
	return (
		<li className="flex flex-col gap-3 rounded-field border border-border p-4">
			<div className="flex items-start justify-between gap-3">
				<span className="flex min-w-0 flex-col">
					<span className="font-medium">{title}</span>
					{detail ? <span className="text-sm text-muted">{detail}</span> : null}
				</span>
				{amount === null ? null : <span className="shrink-0 font-bold tabular-nums">{formatToman(amount)}</span>}
			</div>
			{amount === null ? <p className="text-sm text-muted">{p.nextUnknown}</p> : waiting ? <Notice tone="info">{p.waiting}</Notice> : (
				<div className="flex flex-wrap gap-2">
					{online ? <PayOnline what={online} /> : null}
					<Button size="sm" variant={online ? "secondary" : "primary"} onPress={onSend}>{p.send}</Button>
				</div>
			)}
		</li>
	);
}

function Receipts({ rows }: { rows: MyPayments["receipts"] }) {
	if (rows.length === 0) return <EmptyState title={p.receiptsNone} />;
	return (
		<ul className="flex flex-col gap-3">
			{rows.map((row) => (
				<li key={row.id} className="flex flex-col gap-2 rounded-field border border-border p-3">
					<div className="flex items-start justify-between gap-3">
						<span className="flex min-w-0 flex-col">
							<span className="font-medium">{row.title}</span>
							<span className="text-sm text-muted tabular-nums">{formatToman(row.amount)} · {row.date}</span>
						</span>
						<StatusChip size="sm" tone={RECEIPT_TONE[row.status]} label={row.status_label} />
					</div>
					{row.reject_reason ? <Notice tone="danger">{fill(p.reason, { reason: row.reject_reason })}</Notice> : null}
				</li>
			))}
		</ul>
	);
}

function SendForm({ target, card, onDone }: { target: Target; card: string | null; onDone: () => void }) {
	const queryClient = useQueryClient();
	const [amount, setAmount] = useState<number | undefined>(target.amount);
	const [file, setFile] = useState<File | null>(null);
	const send = useMutation({
		mutationFn: (picked: File) => sendReceipt({ course: target.course, amount: amount ?? 0, next: target.next, file: picked }),
		onSuccess: (page) => { queryClient.setQueryData(myPaymentsQuery.queryKey, page); onDone(); },
	});
	return (
		<div className="flex flex-col gap-4">
			{send.isError ? <Notice tone="danger" role="alert">{send.error.message}</Notice> : null}
			{card ? <CopyField label={p.card} value={card} /> : null}
			<AmountField label={p.amount} value={amount} onChange={setAmount} />
			<FilePick label={p.picture} file={file} onChange={setFile} accept="image/png,image/jpeg,image/webp" />
			<Button size="lg" isDisabled={!file || !amount} isPending={send.isPending} onPress={() => { if (file) send.mutate(file); }}>{p.send}</Button>
		</div>
	);
}
