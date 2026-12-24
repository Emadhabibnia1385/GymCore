import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Button, type DataColumn, ListPage, StatusChip } from "@nyxon/nasim";
import { type ListOptions, useListState, useLocalList } from "@nyxon/nasim/list";
import { useState } from "react";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { workoutsQuery } from "./api";
import { byStudent, type StudentRow } from "./byStudent";
import type { Picked } from "./StudentPicker";
import { CreateDialog } from "./WorkoutDialogs";

const w = t.workouts;
const LIST: ListOptions = { pageSize: 20, pageSizes: [20, 50], sort: { column: "iso", direction: "descending" }, filters: { status: null } };
const searchText = (row: StudentRow) => row.name;
const COLUMNS: DataColumn<StudentRow>[] = [
	{ id: "name", header: w.student, isRowHeader: true, allowsSorting: true, cell: (row) => <span className="font-medium">{row.name}</span> },
	{ id: "programs", header: w.programs, align: "end", allowsSorting: true, cardSummary: true, cell: (row) => formatNumber(row.programs) },
	{ id: "iso", header: w.lastDate, allowsSorting: true, cardSummary: true, cell: (row) => <span className="tabular-nums">{row.date}</span> },
	{ id: "status", header: w.state, cell: (row) => <StatusChip size="sm" tone={row.drafts ? "warning" : "success"} label={row.drafts ? fill(w.draftsOf, { n: formatNumber(row.drafts) }) : w.sent} /> },
];

/** The students who have built programs, each once; a row opens that student's programs. */
export function WorkoutsTab({ person }: { person: Picked | null }) {
	const navigate = useNavigate();
	const query = useQuery(workoutsQuery);
	const [creating, setCreating] = useState(person !== null);
	const list = useListState(LIST);
	const all = byStudent(query.data ?? []);
	const { rows, total } = useLocalList(all, list.params, { searchText });

	return (
		<>
			<ListPage
				list={list}
				label={w.list}
				search={w.studentSearch}
				columns={COLUMNS}
				rows={query.data ? rows : undefined}
				total={total}
				isPending={query.isPending}
				isError={query.isError}
				refetch={() => query.refetch()}
				tabs={[{ id: "all", label: w.all, count: all.length }, { id: "draft", label: w.withDraft, count: all.filter((row) => row.drafts).length }]}
				actions={<Button onPress={() => setCreating(true)}>{w.create}</Button>}
				emptyTitle={w.none}
				onRowAction={(id) => void navigate({ to: "/plans/student/$id", params: { id } })}
			/>
			{creating ? <CreateDialog person={person} onClose={() => setCreating(false)} onMade={(id) => void navigate({ to: "/plans/workout/$id", params: { id } })} /> : null}
		</>
	);
}
