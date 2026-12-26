import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BottomSheet, Button, ConfirmDialog, CopyButton, EmptyState, ErrorState, LtrText, Notice, PageSkeleton, StatusChip } from "@nyxon/nasim";
import { useState } from "react";
import { formatNumber, formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { type Code, codesQuery, deleteCode } from "./api";
import { CodeForm } from "./CodeForm";

const g = t.growth;

function details(row: Code): string {
	return [
		row.percent === null ? fill(g.offAmount, { amount: formatToman(row.amount ?? 0) }) : fill(g.off, { n: formatNumber(row.percent) }),
		row.product, row.new_only ? g.newOnly : null, row.expires ? fill(g.until, { date: row.expires }) : null, row.title,
	].filter(Boolean).join(" · ");
}

export function CodesTab() {
	const queryClient = useQueryClient();
	const { data, isPending, isError, refetch } = useQuery(codesQuery);
	const [editing, setEditing] = useState<{ row: Code | null } | null>(null);
	const [removing, setRemoving] = useState<Code | null>(null);
	const refresh = () => queryClient.invalidateQueries({ queryKey: ["admin", "growth"] });
	const remove = useMutation({ mutationFn: (id: number) => deleteCode(id), onSuccess: refresh, onSettled: () => setRemoving(null) });
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState onRetry={() => void refetch()} />;
	return (
		<>
			<div className="flex flex-wrap items-center justify-between gap-3"><p className="text-sm text-muted">{g.codesHint}</p><Button size="sm" onPress={() => setEditing({ row: null })}>{g.newCode}</Button></div>
			{remove.isError ? <Notice tone="danger" role="alert">{remove.error.message}</Notice> : null}
			{data.length === 0 ? <EmptyState title={g.codesNone} /> : (
				<ul className="grid grid-cols-1 gap-3 lg:grid-cols-2">
					{data.map((row) => (
						<li key={row.id} className="flex flex-col justify-between gap-3 rounded-field border border-border bg-surface p-4">
							<div className="flex items-start justify-between gap-3">
								<div className="flex min-w-0 flex-col gap-1">
									<LtrText className="font-mono text-lg font-bold">{row.code}</LtrText>
									<span className="text-sm text-muted">{details(row)}</span>
								</div>
								<StatusChip size="sm" tone={row.expired ? "warning" : row.active ? "success" : "neutral"} label={row.expired ? g.expired : row.active ? g.active : g.inactive} />
							</div>
							<p className="text-sm">{row.max_uses ? fill(g.usesOf, { n: formatNumber(row.uses), max: formatNumber(row.max_uses) }) : fill(g.uses, { n: formatNumber(row.uses) })}{row.revenue ? ` · ${fill(g.sold, { amount: formatToman(row.revenue) })}` : ""}</p>
							<div className="flex flex-wrap items-center gap-2">
								{row.link ? <CopyButton value={row.link} label={g.copyLink} /> : null}
								<Button size="sm" variant="secondary" aria-label={`${t.common.edit} ${row.code}`} onPress={() => setEditing({ row })}>{t.common.edit}</Button>
								<Button size="sm" variant="danger-soft" aria-label={`${t.common.delete} ${row.code}`} onPress={() => setRemoving(row)}>{t.common.delete}</Button>
							</div>
						</li>
					))}
				</ul>
			)}
			<BottomSheet isOpen={editing !== null} onOpenChange={(open) => !open && setEditing(null)} title={editing?.row ? g.editCode : g.newCode}>
				{editing ? <CodeForm key={editing.row?.id ?? 0} row={editing.row} onDone={async () => { await refresh(); setEditing(null); }} /> : null}
			</BottomSheet>
			<ConfirmDialog isOpen={removing !== null} onOpenChange={(open) => !open && setRemoving(null)} tone="danger" title={fill(g.deleteTitle, { code: removing?.code ?? "" })} description={g.deleteBody} confirmLabel={t.common.delete} isPending={remove.isPending} onConfirm={() => { if (removing) remove.mutate(removing.id); }} />
		</>
	);
}
