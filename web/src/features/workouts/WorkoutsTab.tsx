import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Button, ConfirmDialog, type DataColumn, ListPage, Modal, Notice, RowActions, StatusChip, TextField } from "@nyxon/nasim";
import { type ListOptions, useListState, useLocalList } from "@nyxon/nasim/list";
import { useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { copyWorkout, createWorkout, deleteWorkout, workoutsQuery, type WorkoutRow } from "./api";
import { type Picked, StudentPicker } from "./StudentPicker";

const w = t.workouts;
type Row = Omit<WorkoutRow, "id"> & { id: string; status: "sent" | "draft" };

const LIST: ListOptions = { pageSize: 20, pageSizes: [20, 50], sort: { column: "iso", direction: "descending" }, filters: { status: null } };
const searchText = (row: Row) => `${row.person_name} ${row.title}`;
const COLUMNS: DataColumn<Row>[] = [
	{ id: "person_name", header: w.student, isRowHeader: true, allowsSorting: true, cell: (row) => <span className="font-medium">{row.person_name}</span> },
	{ id: "title", header: w.titleField, cell: (row) => row.title },
	{ id: "iso", header: w.date, allowsSorting: true, cardSummary: true, cell: (row) => <span className="tabular-nums">{row.date}</span> },
	{ id: "items", header: w.items, align: "end", cell: (row) => formatNumber(row.items) },
	{ id: "status", header: w.state, cardSummary: true, cell: (row) => <StatusChip size="sm" tone={row.sent ? "success" : "warning"} label={row.sent ? w.sent : w.draft} /> },
];

export function WorkoutsTab({ person }: { person: Picked | null }) {
	const navigate = useNavigate();
	const queryClient = useQueryClient();
	const query = useQuery(workoutsQuery);
	const [creating, setCreating] = useState(person !== null);
	const [copying, setCopying] = useState<Row | null>(null);
	const [removing, setRemoving] = useState<Row | null>(null);
	const list = useListState(LIST);
	const all: Row[] = (query.data ?? []).map((row) => ({ ...row, id: String(row.id), status: row.sent ? "sent" : "draft" }));
	const { rows, total } = useLocalList(all, list.params, { searchText });
	const open = (id: string) => void navigate({ to: "/plans/workout/$id", params: { id } });
	const remove = useMutation({
		mutationFn: (row: Row) => deleteWorkout(Number(row.id)),
		onSuccess: async () => {
			setRemoving(null);
			await queryClient.invalidateQueries({ queryKey: ["admin", "workouts"] });
		},
	});
	const count = (status: Row["status"]) => all.filter((row) => row.status === status).length;

	return (
		<>
			<ListPage
				list={list}
				label={w.list}
				search={w.search}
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
						label={fill(w.actionsOf, { name: row.person_name })}
						items={[{ id: "open", label: w.open }, { id: "copy", label: w.copy }, ...(row.sent ? [] : [{ id: "remove", label: w.remove, tone: "danger" as const }])]}
						onAction={(action) => (action === "open" ? open(row.id) : action === "copy" ? setCopying(row) : setRemoving(row))}
					/>
				)}
			/>
			{creating ? <CreateDialog person={person} onClose={() => setCreating(false)} onMade={open} /> : null}
			{copying ? <CopyDialog row={copying} onClose={() => setCopying(null)} onMade={open} /> : null}
			<ConfirmDialog isOpen={removing !== null} onOpenChange={(isOpen) => !isOpen && setRemoving(null)} tone="danger" title={w.removeTitle} description={w.removeBody} confirmLabel={t.manage.deleteGo} isPending={remove.isPending} onConfirm={() => { if (removing) remove.mutate(removing); }}>
				{remove.isError ? <Notice tone="danger" role="alert">{remove.error.message}</Notice> : null}
			</ConfirmDialog>
		</>
	);
}

function CreateDialog({ person, onClose, onMade }: { person: Picked | null; onClose: () => void; onMade: (id: string) => void }) {
	const queryClient = useQueryClient();
	const [student, setStudent] = useState(person);
	const [title, setTitle] = useState<string>(w.defaultTitle);
	const make = useMutation({
		mutationFn: () => createWorkout({ person_id: student!.id, title: title.trim() }),
		onSuccess: async (made) => {
			await queryClient.invalidateQueries({ queryKey: ["admin", "workouts"] });
			onMade(String(made.id));
		},
	});
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={w.create} description={w.createHint} isBusy={make.isPending} footer={<Button isDisabled={!student || !title.trim()} isPending={make.isPending} onPress={() => make.mutate()}>{w.createGo}</Button>}>
			<div className="flex min-h-64 flex-col gap-4">
				{make.isError ? <Notice tone="danger" role="alert">{make.error.message}</Notice> : null}
				<StudentPicker value={student} onChange={setStudent} />
				<TextField label={w.titleField} value={title} onChange={setTitle} maxLength={150} isRequired />
			</div>
		</Modal>
	);
}

function CopyDialog({ row, onClose, onMade }: { row: Row; onClose: () => void; onMade: (id: string) => void }) {
	const queryClient = useQueryClient();
	const [student, setStudent] = useState<Picked | null>(null);
	const copy = useMutation({
		mutationFn: () => copyWorkout(Number(row.id), student!.id),
		onSuccess: async (made) => {
			await queryClient.invalidateQueries({ queryKey: ["admin", "workouts"] });
			onMade(String(made.id));
		},
	});
	return (
		<Modal isOpen onOpenChange={(isOpen) => !isOpen && onClose()} title={fill(w.copyTitle, { title: row.title })} description={w.copyHint} isBusy={copy.isPending} footer={<Button isDisabled={!student} isPending={copy.isPending} onPress={() => copy.mutate()}>{w.copyGo}</Button>}>
			<div className="flex min-h-64 flex-col gap-4">
				{copy.isError ? <Notice tone="danger" role="alert">{copy.error.message}</Notice> : null}
				<StudentPicker value={student} onChange={setStudent} />
			</div>
		</Modal>
	);
}
