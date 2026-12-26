import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Button, ConfirmDialog, type DataColumn, ListPage, Notice, PageHeader, RowActions, StatusChip } from "@nyxon/nasim";
import { type ListOptions, useListState, useLocalList } from "@nyxon/nasim/list";
import { useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { deleteWorkout, workoutsQuery, type WorkoutRow } from "./api";
import { TemplateDialog } from "./TemplateDialog";
import { CopyDialog, CreateDialog } from "./WorkoutDialogs";

const w = t.workouts;
type Row = Omit<WorkoutRow, "id"> & { id: string; status: "sent" | "draft" };

const LIST: ListOptions = { pageSize: 20, pageSizes: [20, 50], sort: { column: "iso", direction: "descending" }, filters: { status: null } };
const searchText = (row: Row) => row.title;
const COLUMNS: DataColumn<Row>[] = [
	{ id: "title", header: w.titleField, isRowHeader: true, cell: (row) => <span className="font-medium">{row.title}</span> },
	{ id: "iso", header: w.date, allowsSorting: true, cardSummary: true, cell: (row) => <span className="tabular-nums">{row.date}</span> },
	{ id: "items", header: w.items, align: "end", cell: (row) => formatNumber(row.items) },
	{ id: "status", header: w.state, cardSummary: true, cell: (row) => <StatusChip size="sm" tone={row.sent ? "success" : "warning"} label={row.sent ? w.sent : w.draft} /> },
];

/** One student's built programs, newest first. */
export function StudentWorkoutsPage({ id }: { id: number }) {
	const navigate = useNavigate();
	const queryClient = useQueryClient();
	const query = useQuery(workoutsQuery);
	const [creating, setCreating] = useState(false);
	const [copying, setCopying] = useState<Row | null>(null);
	const [keeping, setKeeping] = useState<Row | null>(null);
	const [removing, setRemoving] = useState<Row | null>(null);
	const list = useListState(LIST);
	const all: Row[] = (query.data ?? []).filter((row) => row.person_id === id).map((row) => ({ ...row, id: String(row.id), status: row.sent ? "sent" : "draft" }));
	const name = all[0]?.person_name;
	const { rows, total } = useLocalList(all, list.params, { searchText });
	const open = (workout: string) => void navigate({ to: "/plans/workout/$id", params: { id: workout } });
	const remove = useMutation({
		mutationFn: (row: Row) => deleteWorkout(Number(row.id)),
		onSuccess: async () => {
			setRemoving(null);
			await queryClient.invalidateQueries({ queryKey: ["admin", "workouts"] });
		},
	});
	const count = (status: Row["status"]) => all.filter((row) => row.status === status).length;

	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={name ?? w.list} description={name && w.list} backHref="/plans" />
			<ListPage
				list={list}
				label={w.list}
				search={w.searchTitle}
				columns={COLUMNS}
				rows={query.data ? rows : undefined}
				total={total}
				isPending={query.isPending}
				isError={query.isError}
				refetch={() => query.refetch()}
				tabs={[{ id: "all", label: w.all, count: all.length }, { id: "sent", label: w.sent, count: count("sent") }, { id: "draft", label: w.draft, count: count("draft") }]}
				actions={<Button onPress={() => setCreating(true)}>{w.create}</Button>}
				emptyTitle={w.none}
				onRowAction={open}
				rowActions={(row) => (
					<RowActions
						label={fill(w.actionsOf, { name: row.title })}
						items={[{ id: "open", label: w.open }, { id: "copy", label: w.copy }, { id: "keep", label: t.templates.save }, ...(row.sent ? [] : [{ id: "remove", label: w.remove, tone: "danger" as const }])]}
						onAction={(action) => (action === "open" ? open(row.id) : action === "copy" ? setCopying(row) : action === "keep" ? setKeeping(row) : setRemoving(row))}
					/>
				)}
			/>
			{creating ? <CreateDialog person={name ? { id, name } : null} onClose={() => setCreating(false)} onMade={open} /> : null}
			{copying ? <CopyDialog row={copying} onClose={() => setCopying(null)} onMade={open} /> : null}
			{keeping ? <TemplateDialog row={keeping} onClose={() => setKeeping(null)} /> : null}
			<ConfirmDialog isOpen={removing !== null} onOpenChange={(isOpen) => !isOpen && setRemoving(null)} tone="danger" title={w.removeTitle} description={w.removeBody} confirmLabel={t.manage.deleteGo} isPending={remove.isPending} onConfirm={() => { if (removing) remove.mutate(removing); }}>
				{remove.isError ? <Notice tone="danger" role="alert">{remove.error.message}</Notice> : null}
			</ConfirmDialog>
		</div>
	);
}
