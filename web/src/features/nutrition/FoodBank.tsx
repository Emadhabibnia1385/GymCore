import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button, Collapsible, ConfirmDialog, type DataColumn, ListPage, Notice, RowActions } from "@nyxon/nasim";
import { type ListOptions, useListState, useLocalList } from "@nyxon/nasim/list";
import { useMemo, useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { FilePick } from "@/shared/FilePick";
import { download } from "@/shared/download";
import { clearFoods, deleteFood, FOODS_TABLE, foodsQuery, importFoods } from "./api";
import { FoodDialog } from "./FoodDialog";
import { sameText } from "@/shared/search";
import type { Food } from "./week";

const f = t.nutrition.food;
type Row = Omit<Food, "id"> & { id: string; status: "full" | "blank" };

const LIST: ListOptions = { pageSize: 20, pageSizes: [20, 50, 100], sort: { column: "name", direction: "ascending" }, filters: { status: null } };
/** With and without its half-spaces, so «نان‌ سنگک» is found however it is typed. */
const searchText = (row: Row) => `${row.name} ${row.name.replaceAll("\u200c", " ")} ${sameText(row.name)}`;
const figure = (value: number | null) => (value === null ? f.unknown : formatNumber(value));
const COLUMNS: DataColumn<Row>[] = [
	{ id: "name", header: f.name, isRowHeader: true, allowsSorting: true, cell: (row) => <bdi className="font-medium">{row.name}</bdi> },
	{ id: "kcal", header: t.nutrition.names.calories, align: "end", allowsSorting: true, cardSummary: true, cell: (row) => figure(row.kcal) },
	{ id: "protein", header: t.nutrition.names.protein, align: "end", allowsSorting: true, cell: (row) => figure(row.protein) },
	{ id: "carbs", header: t.nutrition.names.carbs, align: "end", allowsSorting: true, cell: (row) => figure(row.carbs) },
	{ id: "fat", header: t.nutrition.names.fat, align: "end", allowsSorting: true, cell: (row) => figure(row.fat) },
	{ id: "unit", header: f.firstUnit, cardSummary: true, cell: (row) => (row.units[0] ? fill(f.unitIs, { unit: row.units[0].name, n: formatNumber(row.units[0].grams) }) : f.unknown) },
];

/** The coach's own food table: every figure in its column, a tap on a row edits it. */
export function FoodBank() {
	const queryClient = useQueryClient();
	const query = useQuery(foodsQuery);
	const [editing, setEditing] = useState<Food | "new" | null>(null);
	const [removing, setRemoving] = useState<Row | null>(null);
	const list = useListState(LIST);
	const all = useMemo<Row[]>(() => (query.data ?? []).map((food) => ({ ...food, id: String(food.id), status: food.kcal === null ? "blank" : "full" })), [query.data]);
	const { rows, total } = useLocalList(all, list.params, { searchText });
	const remove = useMutation({ mutationFn: (row: Row) => deleteFood(Number(row.id)), onSuccess: async () => { setRemoving(null); await queryClient.invalidateQueries({ queryKey: foodsQuery.queryKey }); } });
	const edit = (id: string) => setEditing(query.data?.find((food) => String(food.id) === id) ?? null);
	const blank = all.filter((row) => row.status === "blank").length;
	return (
		<section className="flex flex-col gap-4">
			<div className="flex flex-col gap-1">
				<h2 className="text-lg font-semibold">{f.bank}</h2>
				<p className="text-sm text-muted">{f.bankHint}</p>
			</div>
			<FoodTable />
			<ListPage
				list={list}
				label={f.bank}
				search={f.search}
				columns={COLUMNS}
				rows={query.data ? rows : undefined}
				total={total}
				isPending={query.isPending}
				isError={query.isError}
				refetch={() => query.refetch()}
				tabs={[{ id: "all", label: f.all, count: all.length }, { id: "full", label: f.withFigures, count: all.length - blank }, { id: "blank", label: f.blank, count: blank }]}
				actions={<Button onPress={() => setEditing("new")}>{f.add}</Button>}
				emptyTitle={f.empty}
				onRowAction={edit}
				rowActions={(row) => (
					<RowActions label={fill(t.workouts.actionsOf, { name: row.name })} items={[{ id: "edit", label: t.common.edit }, { id: "remove", label: t.common.delete, tone: "danger" }]} onAction={(id) => (id === "edit" ? edit(row.id) : setRemoving(row))} />
				)}
			/>
			{editing ? <FoodDialog food={editing === "new" ? null : editing} onClose={() => setEditing(null)} /> : null}
			<ConfirmDialog isOpen={removing !== null} onOpenChange={(isOpen) => !isOpen && setRemoving(null)} tone="danger" title={fill(f.removeTitle, { name: removing?.name ?? "" })} description={f.removeBody} confirmLabel={t.manage.deleteGo} isPending={remove.isPending} onConfirm={() => { if (removing) remove.mutate(removing); }}>
				{remove.isError ? <Notice tone="danger" role="alert">{remove.error.message}</Notice> : null}
			</ConfirmDialog>
		</section>
	);
}

/** The whole bank out to Excel and back, or emptied for a coach who starts with his own foods. */
function FoodTable() {
	const queryClient = useQueryClient();
	const [clearing, setClearing] = useState(false);
	const refresh = () => queryClient.invalidateQueries({ queryKey: foodsQuery.queryKey });
	const bring = useMutation({ mutationFn: importFoods, onSuccess: refresh });
	const clear = useMutation({ mutationFn: clearFoods, onSuccess: async () => { setClearing(false); await refresh(); } });
	return (
		<Collapsible title={f.table}>
			<div className="flex flex-col gap-4">
				<p className="text-sm text-muted">{f.tableHint}</p>
				{bring.isError ? <Notice tone="danger" role="alert">{bring.error.message}</Notice> : null}
				{bring.isSuccess ? <Notice tone="success" role="status">{bring.data.message}</Notice> : null}
				<div className="flex flex-wrap items-end gap-3">
					<FilePick label={f.tableUpload} file={bring.isPending ? (bring.variables ?? null) : null} onChange={(file) => { if (file) bring.mutate(file); }} accept=".csv" />
					<Button variant="secondary" onPress={() => download(FOODS_TABLE)}>{f.tableDownload}</Button>
					<Button variant="danger-soft" onPress={() => setClearing(true)}>{f.clear}</Button>
				</div>
			</div>
			<ConfirmDialog isOpen={clearing} onOpenChange={setClearing} tone="danger" title={f.clearTitle} description={f.clearBody} confirmLabel={f.clear} isPending={clear.isPending} onConfirm={() => clear.mutate()}>
				{clear.isError ? <Notice tone="danger" role="alert">{clear.error.message}</Notice> : null}
			</ConfirmDialog>
		</Collapsible>
	);
}
