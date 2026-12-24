import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, ConfirmDialog, type DataColumn, ListPage, Modal, Notice, RowActions, StatusChip, TextField } from "@nyxon/nasim";
import { type ListOptions, useListState, useLocalList } from "@nyxon/nasim/list";
import { useState } from "react";
import { fill, t } from "@/strings";
import { createType, deleteType, patchType, typesQuery } from "./api";

const p = t.plans;
type Row = { id: string; title: string; status: "on" | "off" };

const LIST: ListOptions = { pageSize: 20, pageSizes: [20, 50], filters: { status: null } };
const searchText = (row: Row) => row.title;
const COLUMNS: DataColumn<Row>[] = [
	{ id: "title", header: p.typeName, isRowHeader: true, allowsSorting: true, cell: (row) => <span className="font-medium">{row.title}</span> },
	{ id: "status", header: p.columns.state, cardSummary: true, cell: (row) => <StatusChip size="sm" tone={row.status === "on" ? "success" : "neutral"} label={row.status === "on" ? p.active : p.inactive} /> },
];

export function TypesTab() {
	const queryClient = useQueryClient();
	const query = useQuery(typesQuery);
	const [editing, setEditing] = useState<Row | "new" | null>(null);
	const [removing, setRemoving] = useState<Row | null>(null);
	const list = useListState(LIST);
	const all: Row[] = (query.data ?? []).map((row) => ({ id: String(row.id), title: row.title, status: row.active ? "on" : "off" }));
	const { rows, total } = useLocalList(all, list.params, { searchText });
	const refresh = () => queryClient.invalidateQueries({ queryKey: typesQuery.queryKey });
	const toggle = useMutation({ mutationFn: (row: Row) => patchType(Number(row.id), { active: row.status === "off" }), onSuccess: refresh });
	const remove = useMutation({ mutationFn: (row: Row) => deleteType(Number(row.id)), onSuccess: async () => { setRemoving(null); await refresh(); } });
	const on = all.filter((row) => row.status === "on").length;
	return (
		<>
			{toggle.isError ? <Notice tone="danger" role="alert">{toggle.error.message}</Notice> : null}
			<ListPage
				list={list}
				label={p.tabTypes}
				search={p.typeSearch}
				columns={COLUMNS}
				rows={query.data ? rows : undefined}
				total={total}
				isPending={query.isPending}
				isError={query.isError}
				refetch={() => query.refetch()}
				tabs={[{ id: "all", label: p.all, count: all.length }, { id: "on", label: p.active, count: on }, { id: "off", label: p.inactive, count: all.length - on }]}
				actions={<Button onPress={() => setEditing("new")}>{p.addType}</Button>}
				emptyTitle={p.typeNone}
				onRowAction={(id) => setEditing(all.find((row) => row.id === id) ?? null)}
				rowActions={(row) => (
					<RowActions
						label={fill(t.workouts.actionsOf, { name: row.title })}
						items={[{ id: "edit", label: t.common.edit }, { id: "toggle", label: row.status === "on" ? p.turnOff : p.turnOn }, { id: "remove", label: t.common.delete, tone: "danger" }]}
						onAction={(id) => (id === "edit" ? setEditing(row) : id === "toggle" ? toggle.mutate(row) : setRemoving(row))}
					/>
				)}
			/>
			{editing ? <TypeDialog row={editing === "new" ? null : editing} onClose={() => setEditing(null)} onSaved={refresh} /> : null}
			<ConfirmDialog isOpen={removing !== null} onOpenChange={(isOpen) => !isOpen && setRemoving(null)} tone="danger" title={p.deleteTypeTitle} description={p.deleteTypeBody} confirmLabel={t.manage.deleteGo} isPending={remove.isPending} onConfirm={() => { if (removing) remove.mutate(removing); }}>
				{remove.isError ? <Notice tone="danger" role="alert">{remove.error.message}</Notice> : null}
			</ConfirmDialog>
		</>
	);
}

function TypeDialog({ row, onClose, onSaved }: { row: Row | null; onClose: () => void; onSaved: () => Promise<unknown> }) {
	const [title, setTitle] = useState(row?.title ?? "");
	const save = useMutation({
		mutationFn: async () => { await (row ? patchType(Number(row.id), { title: title.trim() }) : createType(title.trim())); },
		onSuccess: async () => { await onSaved(); onClose(); },
	});
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={row ? p.editType : p.addType} isBusy={save.isPending} footer={<Button isDisabled={!title.trim()} isPending={save.isPending} onPress={() => save.mutate()}>{t.common.save}</Button>}>
			<div className="flex flex-col gap-4">
				{save.isError ? <Notice tone="danger" role="alert">{save.error.message}</Notice> : null}
				<TextField label={p.typeName} value={title} onChange={setTitle} maxLength={150} isRequired />
			</div>
		</Modal>
	);
}
