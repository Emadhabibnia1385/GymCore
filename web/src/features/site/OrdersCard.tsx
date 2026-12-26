import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, Notice, SectionCard, StatusChip } from "@nyxon/nasim";
import { useState } from "react";
import { PayOnline } from "@/features/selling";
import { FilePick } from "@/shared/FilePick";
import { formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { cancelOrder, type Orders, ordersQuery, sendReceipt } from "./api";
import { ORDER_TONE } from "./tone";

const o = t.orders;

/** The student's website orders and where to send the receipt; nothing when there are none. */
export function OrdersCard() {
	const { data } = useQuery(ordersQuery);
	if (!data?.rows.length) return null;
	return (
		<SectionCard title={o.title}>
			<ul className="flex flex-col gap-4">{data.rows.map((row) => <Order key={row.id} row={row} card={data.card} online={data.online} />)}</ul>
		</SectionCard>
	);
}

function Order({ row, card, online }: { row: Orders["rows"][number]; card: string | null; online: boolean }) {
	const queryClient = useQueryClient();
	const [file, setFile] = useState<File | null>(null);
	const send = useMutation({
		mutationFn: (picked: File) => sendReceipt(row.id, picked),
		onSuccess: (orders) => { setFile(null); queryClient.setQueryData(ordersQuery.queryKey, orders); },
	});
	const [asking, setAsking] = useState(false);
	const cancel = useMutation({ mutationFn: () => cancelOrder(row.id), onSuccess: (orders) => queryClient.setQueryData(ordersQuery.queryKey, orders), onError: () => setAsking(false) });
	const error = send.error ?? cancel.error;
	return (
		<li className="flex flex-col gap-3 rounded-field border border-border p-4">
			<div className="flex items-start justify-between gap-3">
				<span className="flex flex-col">
					<span className="font-medium">{row.product}</span>
					<span className="text-sm text-muted">{formatToman(row.amount)} · {row.date}</span>
				</span>
				<StatusChip size="sm" tone={ORDER_TONE[row.status]} label={row.status_label} />
			</div>
			{row.reject_reason ? <Notice tone="danger">{fill(o.rejected, { reason: row.reject_reason })}</Notice> : null}
			{row.status === "APPROVED" ? null : (
				<>
					{online && row.status !== "RECEIPT_SENT" ? <div className="flex flex-wrap gap-2"><PayOnline what={{ purpose: "ORDER", id: row.id }} /></div> : null}
					{online && row.status !== "RECEIPT_SENT" ? <p className="text-sm text-muted">{t.gateway.orReceipt}</p> : null}
					{card ? <p className="text-sm">{fill(o.card, { card })}</p> : null}
					{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
					<FilePick label={o.pick} file={file} onChange={setFile} accept="image/png,image/jpeg,image/webp" />
					<div className="flex flex-wrap gap-2">
					<Button size="sm" isDisabled={!file} isPending={send.isPending} onPress={() => { if (file) send.mutate(file); }}>{row.status === "PENDING" ? o.send : o.resend}</Button>
					{row.status === "RECEIPT_SENT" ? null : <Button size="sm" variant="secondary" onPress={() => setAsking(true)}>{t.order.cancel}</Button>}
					</div>
					<ConfirmDialog isOpen={asking} onOpenChange={setAsking} tone="danger" title={t.order.cancelTitle} description={t.order.cancelBody} confirmLabel={t.order.cancel} isPending={cancel.isPending} onConfirm={() => cancel.mutate()} />
				</>
			)}
		</li>
	);
}
