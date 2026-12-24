import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { BottomSheet, Button, EmptyState, ErrorState, Notice, SectionCard, StatusChip, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { RegistrationDialog } from "@/features/site";
import { AmountField } from "@/shared/AmountField";
import { Appear } from "@/shared/Appear";
import { formatNumber, formatToman } from "@/shared/format";
import { ScrollChips } from "@/shared/ScrollChips";
import { fill, t } from "@/strings";
import { approveDeposit, type Deposit, depositsQuery, depositUrl, rejectDeposit, reviewedQuery } from "./api";
import { RECEIPT_TONE } from "./tone";

const p = t.pay;

/** Every transfer waiting for the coach, for a course or an order, in one queue; and those answered. */
export function Deposits() {
	const { data } = useQuery(depositsQuery);
	const [tab, setTab] = useState("waiting");
	return (
		<SectionCard title={p.deposits} description={data?.length ? p.depositsHint : undefined}>
			<div className="flex flex-col gap-4">
				<ScrollChips inset="card" label={p.deposits} value={tab} onChange={setTab} options={[{ value: "waiting", label: fill(p.depositsWaiting, { n: formatNumber(data?.length ?? 0) }) }, { value: "done", label: p.depositsDone }]} />
				<Appear id={tab}>{tab === "waiting" ? <Waiting /> : <Reviewed />}</Appear>
			</div>
		</SectionCard>
	);
}

function Waiting() {
	const { data, isPending, isError, refetch } = useQuery(depositsQuery);
	const [open, setOpen] = useState<Deposit | null>(null);
	if (isPending) return null;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	return (
		<>
			{data.length === 0 ? <EmptyState title={p.depositsNone} /> : (
				<ul className="grid grid-cols-1 gap-3 lg:grid-cols-2">
					{data.map((row) => (
						<li key={`${row.kind}-${row.id}`} className="flex flex-wrap items-center justify-between gap-3 rounded-field border border-border p-4">
							<span className="flex min-w-0 flex-col">
								<span className="font-medium">{row.name}</span>
								<span className="text-sm text-muted">{row.title} · {row.date}</span>
								<span className="font-bold tabular-nums">{formatToman(row.amount)}</span>
							</span>
							<span className="flex items-center gap-2">
								{row.expected !== null && row.expected !== row.amount ? <StatusChip size="sm" tone="warning" label={fill(p.expected, { amount: formatToman(row.expected) })} /> : null}
								<Button size="sm" aria-label={`${p.check} ${row.name}`} onPress={() => setOpen(row)}>{p.check}</Button>
							</span>
						</li>
					))}
				</ul>
			)}
			{open?.kind === "order" ? <RegistrationDialog id={open.id} onClose={() => setOpen(null)} /> : null}
			<BottomSheet isOpen={open?.kind === "course"} onOpenChange={(isOpen) => !isOpen && setOpen(null)} title={open ? fill(p.checkOf, { name: open.name }) : ""}>
				{open?.kind === "course" ? <Check key={open.id} row={open} onDone={() => setOpen(null)} /> : null}
			</BottomSheet>
		</>
	);
}

function Reviewed() {
	const { data, isPending, isError, refetch } = useQuery(reviewedQuery);
	if (isPending) return null;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	if (data.length === 0) return <EmptyState title={p.doneNone} />;
	return (
		<ul className="grid grid-cols-1 gap-3 lg:grid-cols-2">
			{data.map((row) => (
				<li key={row.id} className="flex items-start justify-between gap-3 rounded-field border border-border p-4">
					<span className="flex min-w-0 flex-col">
						<Link to="/students/$id" params={{ id: String(row.person_id) }} className="font-medium underline-offset-4 hover:underline">{row.name}</Link>
						<span className="text-sm text-muted">{row.title} · {row.reviewed}</span>
						<span className="text-sm tabular-nums">{formatToman(row.amount)}</span>
						{row.reject_reason ? <span className="text-sm text-muted">{fill(p.reason, { reason: row.reject_reason })}</span> : null}
						<a href={depositUrl(row.id)} target="_blank" rel="noopener noreferrer" className="text-sm text-accent underline">{p.picture}</a>
					</span>
					<StatusChip size="sm" tone={RECEIPT_TONE[row.status]} label={row.status_label} />
				</li>
			))}
		</ul>
	);
}

function Check({ row, onDone }: { row: Deposit; onDone: () => void }) {
	const queryClient = useQueryClient();
	const [amount, setAmount] = useState<number | undefined>(row.amount);
	const [reason, setReason] = useState("");
	const onSuccess = async () => {
		await queryClient.invalidateQueries({ queryKey: ["admin"] });
		onDone();
	};
	const yes = useMutation({ mutationFn: () => approveDeposit(row.id, amount ?? 0), onSuccess });
	const no = useMutation({ mutationFn: () => rejectDeposit(row.id, reason.trim()), onSuccess });
	const error = yes.error ?? no.error;
	return (
		<div className="flex flex-col gap-4">
			{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
			<p className="text-sm text-muted">{row.title} · {row.date}{row.expected === null ? "" : ` · ${fill(p.expected, { amount: formatToman(row.expected) })}`}</p>
			<a href={depositUrl(row.id)} target="_blank" rel="noopener noreferrer" className="self-center"><img src={depositUrl(row.id)} alt={p.receiptAlt} className="max-h-96 rounded-field border border-border object-contain" /></a>
			{row.for_next ? <Notice tone="info">{fill(p.nextNote, { amount: formatToman(row.expected ?? 0) })}</Notice> : null}
			<AmountField label={p.approvedAmount} value={amount} onChange={setAmount} />
			<Button size="lg" isDisabled={!amount || no.isPending} isPending={yes.isPending} onPress={() => yes.mutate()}>{row.for_next ? p.approveNext : p.approve}</Button>
			<TextField label={p.rejectReason} value={reason} onChange={setReason} maxLength={300} />
			<Button variant="secondary" isDisabled={!reason.trim() || yes.isPending} isPending={no.isPending} onPress={() => no.mutate()}>{p.reject}</Button>
		</div>
	);
}
