import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BottomSheet, Button, ConfirmDialog, EmptyState, ErrorState, Notice, PageHeader, PageSkeleton, SectionCard, StatusChip } from "@nyxon/nasim";
import { useState } from "react";
import { formatToman } from "@/shared/format";
import { fill, t } from "@/strings";
import { type Catalog, catalogQuery, deleteRow, type Kind, moveRow, type Product, type Question } from "./api";
import { ProductForm, QuestionForm } from "./forms";

const c = t.catalog;
type Editing = { kind: "products"; row: Product | null } | { kind: "questions"; row: Question | null };
type Line = { id: number; name: string; detail: string; active: boolean };

export function CatalogPage() {
	const queryClient = useQueryClient();
	const { data, isPending, isError, refetch } = useQuery(catalogQuery);
	const [editing, setEditing] = useState<Editing | null>(null);
	const [removing, setRemoving] = useState<{ kind: Kind; row: Line } | null>(null);
	const store = (fresh: Catalog) => queryClient.setQueryData(catalogQuery.queryKey, fresh);
	const move = useMutation({ mutationFn: ({ kind, id, by }: { kind: Kind; id: number; by: -1 | 1 }) => moveRow(kind, id, by), onSuccess: store });
	const remove = useMutation({ mutationFn: ({ kind, id }: { kind: Kind; id: number }) => deleteRow(kind, id), onSuccess: (fresh) => { setRemoving(null); store(fresh); } });
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	const error = move.error ?? remove.error;

	const products = data.products.map((row) => ({ id: row.id, name: row.title, detail: formatToman(row.price), active: row.active }));
	const questions = data.questions.map((row) => ({ id: row.id, name: row.label, detail: `${c.kinds[row.kind]} · ${row.required ? c.must : c.may}`, active: row.active }));
	const list = (kind: Kind, rows: Line[], none: string, edit: (id: number) => void) => (
		rows.length === 0 ? <EmptyState title={none} /> : (
			<ul className="flex flex-col gap-2">
				{rows.map((row, index) => (
					<li key={row.id} className="flex flex-wrap items-center justify-between gap-3 rounded-field border border-border p-3">
						<span className="flex min-w-0 flex-col">
							<span className="font-medium">{row.name}</span>
							<span className="text-sm text-muted">{row.detail}</span>
						</span>
						<span className="flex flex-wrap items-center gap-2">
							{row.active ? null : <StatusChip size="sm" tone="neutral" label={c.inactive} />}
							<Button size="sm" variant="secondary" isDisabled={index === 0} aria-label={`${c.up} ${row.name}`} onPress={() => move.mutate({ kind, id: row.id, by: -1 })}>{c.up}</Button>
							<Button size="sm" variant="secondary" isDisabled={index === rows.length - 1} aria-label={`${c.down} ${row.name}`} onPress={() => move.mutate({ kind, id: row.id, by: 1 })}>{c.down}</Button>
							<Button size="sm" variant="secondary" aria-label={`${t.common.edit} ${row.name}`} onPress={() => edit(row.id)}>{t.common.edit}</Button>
							<Button size="sm" variant="danger-soft" aria-label={`${t.common.delete} ${row.name}`} onPress={() => setRemoving({ kind, row })}>{t.common.delete}</Button>
						</span>
					</li>
				))}
			</ul>
		)
	);

	const done = (fresh: Catalog) => { store(fresh); setEditing(null); };
	const title = editing?.kind === "questions" ? (editing.row ? c.editQuestion : c.addQuestion) : editing?.row ? c.editProduct : c.addProduct;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={c.title} description={c.hint} />
			{error ? <Notice tone="danger" role="alert">{error.message}</Notice> : null}
			<div className="grid grid-cols-1 items-start gap-4 xl:grid-cols-2">
			<SectionCard title={c.products} description={c.productsHint} actions={<Button size="sm" onPress={() => setEditing({ kind: "products", row: null })}>{c.addProduct}</Button>}>
				{list("products", products, c.noProducts, (id) => setEditing({ kind: "products", row: data.products.find((row) => row.id === id) ?? null }))}
			</SectionCard>
			<SectionCard title={c.questions} description={c.questionsHint} actions={<Button size="sm" onPress={() => setEditing({ kind: "questions", row: null })}>{c.addQuestion}</Button>}>
				{list("questions", questions, c.noQuestions, (id) => setEditing({ kind: "questions", row: data.questions.find((row) => row.id === id) ?? null }))}
			</SectionCard>
			</div>
			<BottomSheet isOpen={editing !== null} onOpenChange={(open) => !open && setEditing(null)} title={title}>
				{editing?.kind === "products" ? <ProductForm key={editing.row?.id ?? 0} row={editing.row} onDone={done} /> : editing ? <QuestionForm key={editing.row?.id ?? 0} row={editing.row} onDone={done} /> : null}
			</BottomSheet>
			<ConfirmDialog isOpen={removing !== null} onOpenChange={(open) => !open && setRemoving(null)} tone="danger" title={fill(c.deleteTitle, { name: removing?.row.name ?? "" })} description={c.deleteBody} confirmLabel={t.common.delete} isPending={remove.isPending} onConfirm={() => { if (removing) remove.mutate({ kind: removing.kind, id: removing.row.id }); }} />
		</div>
	);
}
