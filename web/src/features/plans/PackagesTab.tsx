import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { BottomSheet, Button, type DataColumn, ListPage, Notice, StatusChip, TextAreaField, TextField } from "@nyxon/nasim";
import { type ListOptions, useListState, useLocalList } from "@nyxon/nasim/list";
import { useState } from "react";
import { formatNumber } from "@/shared/format";
import { t } from "@/strings";
import { createPackage, packagesQuery } from "./api";

const p = t.plans;
type Row = { id: string; title: string; items: number; recipients: number; status: "on" | "off" };

const LIST: ListOptions = { pageSize: 20, pageSizes: [20, 50], filters: { status: null } };
const searchText = (row: Row) => row.title;
const COLUMNS: DataColumn<Row>[] = [
	{ id: "title", header: p.packageTitle, isRowHeader: true, allowsSorting: true, cell: (row) => <span className="font-medium">{row.title}</span> },
	{ id: "items", header: p.columns.items, align: "end", allowsSorting: true, cardSummary: true, cell: (row) => formatNumber(row.items) },
	{ id: "recipients", header: p.columns.recipients, align: "end", allowsSorting: true, cardSummary: true, cell: (row) => formatNumber(row.recipients) },
	{ id: "status", header: p.columns.state, cell: (row) => <StatusChip size="sm" tone={row.status === "on" ? "success" : "neutral"} label={row.status === "on" ? p.active : p.inactive} /> },
];

export function PackagesTab() {
	const navigate = useNavigate();
	const query = useQuery(packagesQuery);
	const [open, setOpen] = useState(false);
	const list = useListState(LIST);
	const all: Row[] = (query.data ?? []).map((row) => ({ id: String(row.id), title: row.title, items: row.items, recipients: row.recipients, status: row.active ? "on" : "off" }));
	const { rows, total } = useLocalList(all, list.params, { searchText });
	const on = all.filter((row) => row.status === "on").length;
	const show = (id: string) => void navigate({ to: "/plans/package/$id", params: { id } });
	return (
		<>
			<ListPage
				list={list}
				label={p.tabPackages}
				search={p.packageSearch}
				columns={COLUMNS}
				rows={query.data ? rows : undefined}
				total={total}
				isPending={query.isPending}
				isError={query.isError}
				refetch={() => query.refetch()}
				tabs={[{ id: "all", label: p.all, count: all.length }, { id: "on", label: p.active, count: on }, { id: "off", label: p.inactive, count: all.length - on }]}
				actions={<Button onPress={() => setOpen(true)}>{p.addPackage}</Button>}
				emptyTitle={p.packagesNone}
				onRowAction={show}
			/>
			{open ? <NewPackage onClose={() => setOpen(false)} onMade={show} /> : null}
		</>
	);
}

function NewPackage({ onClose, onMade }: { onClose: () => void; onMade: (id: string) => void }) {
	const queryClient = useQueryClient();
	const [title, setTitle] = useState("");
	const [description, setDescription] = useState("");
	const add = useMutation({
		mutationFn: () => createPackage({ title: title.trim(), description: description.trim() || null }),
		onSuccess: async (made) => {
			await queryClient.invalidateQueries({ queryKey: ["admin"] });
			onClose();
			onMade(String(made.id));
		},
	});
	return (
		<BottomSheet isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={p.addPackage}>
			<div className="flex flex-col gap-4">
				{add.isError ? <Notice tone="danger" role="alert">{add.error.message}</Notice> : null}
				<TextField label={p.packageTitle} value={title} onChange={setTitle} maxLength={150} isRequired />
				<TextAreaField label={p.packageDescription} value={description} onChange={setDescription} rows={3} maxLength={1500} />
				<Button size="lg" isDisabled={!title.trim()} isPending={add.isPending} onPress={() => add.mutate()}>{t.common.save}</Button>
			</div>
		</BottomSheet>
	);
}
