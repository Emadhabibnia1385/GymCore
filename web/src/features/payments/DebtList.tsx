import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, EmptyState, ErrorState, Notice, StatusChip } from "@nyxon/nasim";
import { useState } from "react";
import { owingQuery, PaymentSheet, type PaymentTarget } from "@/features/money";
import { formatToman } from "@/shared/format";
import { PersonAvatar } from "@/shared/PersonAvatar";
import { fill, t } from "@/strings";
import { remindDebt } from "./api";

const m = t.money;
const p = t.pay;

/** Who still owes, with the two things to do about it: record a payment, or remind them. */
export function DebtList() {
	const queryClient = useQueryClient();
	const { data, isPending, isError, refetch } = useQuery(owingQuery);
	const [payment, setPayment] = useState<PaymentTarget | null>(null);
	const remind = useMutation({ mutationFn: remindDebt, onSuccess: () => queryClient.invalidateQueries({ queryKey: owingQuery.queryKey }) });
	if (isPending) return null;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	if (data.length === 0) return <EmptyState title={m.owingNone} />;
	return (
		<div className="flex flex-col gap-3">
			<p className="text-sm text-muted">{p.debtsHint}</p>
			{remind.isError ? <Notice tone="danger" role="alert">{remind.error.message}</Notice> : remind.isSuccess ? <Notice tone="success" role="status">{remind.data.message}</Notice> : null}
			<ul className="flex flex-col gap-2">
				{data.map((row) => (
					<li key={row.course_id} className="flex flex-col gap-3 rounded-field border border-border bg-surface p-3">
						<div className="flex items-center justify-between gap-3">
							<span className="flex min-w-0 items-center gap-3">
								<PersonAvatar id={row.person_id} name={row.student} src={row.avatar ? `/api/admin/students/${row.person_id}/avatar?v=${row.avatar}` : null} character={row.character} />
								<span className="flex min-w-0 flex-col">
									<span className="truncate font-medium">{row.student}</span>
									<span className="truncate text-xs text-muted">{row.class_title}{row.reminded ? ` · ${fill(p.reminded, { date: row.reminded })}` : ""}</span>
								</span>
							</span>
							<StatusChip size="sm" tone="danger" label={formatToman(row.amount)} />
						</div>
						<div className="flex flex-wrap gap-2">
							<Button size="sm" aria-label={`${m.recordPayment} ${row.student}`} onPress={() => setPayment({ personId: row.person_id, courseId: row.course_id, name: row.student, course: row.class_title })}>{m.recordPayment}</Button>
							<Button size="sm" variant="secondary" aria-label={`${p.remind} ${row.student}`} isPending={remind.isPending && remind.variables === row.course_id} onPress={() => remind.mutate(row.course_id)}>{p.remind}</Button>
						</div>
					</li>
				))}
			</ul>
			<PaymentSheet target={payment} onClose={() => setPayment(null)} />
		</div>
	);
}
