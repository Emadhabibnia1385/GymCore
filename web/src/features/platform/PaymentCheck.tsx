import { useMutation } from "@tanstack/react-query";
import { Button, Notice, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { approvePayment, paymentReceiptUrl, type PlatformPayment, rejectPayment } from "./api";

const p = t.platform;

export function PaymentCheck({ row, onDone }: { row: PlatformPayment; onDone: () => Promise<void> }) {
	const [reason, setReason] = useState("");
	const yes = useMutation({ mutationFn: () => approvePayment(row.id), onSuccess: onDone });
	const no = useMutation({ mutationFn: () => rejectPayment(row.id, reason.trim()), onSuccess: onDone });
	const error = yes.error ?? no.error;
	const url = paymentReceiptUrl(row.id);
	return (
		<div className="flex flex-col gap-4">
			{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
			<p className="text-sm text-muted">{row.title} · {row.date} · <span className="font-bold text-foreground">{formatToman(row.amount)}</span></p>
			{row.has_receipt ? <a href={url} target="_blank" rel="noopener noreferrer" className="self-center"><img src={url} alt={fill(p.receipt, { name: row.coach })} className="max-h-96 rounded-field border border-border object-contain" /></a> : null}
			<Button size="lg" isDisabled={no.isPending} isPending={yes.isPending} onPress={() => yes.mutate()}>{p.approve}</Button>
			<TextField label={p.rejectReason} value={reason} onChange={setReason} maxLength={300} />
			<Button variant="secondary" isDisabled={reason.trim().length < 3 || yes.isPending} isPending={no.isPending} onPress={() => no.mutate()}>{p.reject}</Button>
		</div>
	);
}
