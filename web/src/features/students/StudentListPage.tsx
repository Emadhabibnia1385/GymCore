import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { Button, type DataColumn, EmptyState, ListPage, PageHeader, StatusChip, type StatusTone, UsageBar } from "@nyxon/nasim";
import { type ListOptions, useListUrlState, useLocalList } from "@nyxon/nasim/list";
import { useState } from "react";
import { termLeft } from "@/features/courses";
import { emptyStudent, StudentFormSheet, type StudentDraft } from "@/features/manage";
import { formatNumber, formatToman } from "@/shared/format";
import { PersonAvatar } from "@/shared/PersonAvatar";
import { fill, t } from "@/strings";
import { studentsQuery, type StudentRow } from "./api";

const s = t.students;
type Filter = "all" | "online" | "inPerson" | "active" | "ending" | "ended" | "none" | "owing";

const ENDING_DAYS = 7;
const running = (row: StudentRow) => row.state === "active" || (row.days_left ?? -1) >= 0;
const ending = (row: StudentRow) => running(row) && (row.state === "active" ? (row.remaining ?? 0) <= 2 : (row.days_left ?? 0) <= ENDING_DAYS);
const MATCH: Record<Filter, (row: StudentRow) => boolean> = {
	all: () => true,
	online: (row) => row.kind === "ONLINE",
	inPerson: (row) => row.kind === "IN_PERSON",
	active: running,
	ending,
	ended: (row) => row.state === "ended" || (row.days_left ?? 0) < 0,
	none: (row) => row.state === "none" || (row.state === "online" && row.days_left === null),
	owing: (row) => row.owing > 0,
};

function stateOf(row: StudentRow): { tone: StatusTone; label: string } {
	if (row.state === "active") return { tone: ending(row) ? "warning" : "success", label: fill(s.sessionsLeft, { n: formatNumber(row.remaining ?? 0) }) };
	if (row.state === "ended") return { tone: "danger", label: s.ended };
	if (row.state === "online" && row.days_left !== null) return { tone: row.days_left < 0 ? "danger" : ending(row) ? "warning" : "success", label: termLeft({ status: "ACTIVE", days_left: row.days_left }) };
	if (row.state === "online") {
		const parts = [row.programs ? fill(s.programCount, { n: formatNumber(row.programs) }) : "", row.packages ? fill(s.packageCount, { n: formatNumber(row.packages) }) : ""].filter(Boolean);
		return { tone: parts.length ? "info" : "neutral", label: parts.join(" · ") || s.noProgram };
	}
	return { tone: "neutral", label: s.noCourse };
}

type Row = Omit<StudentRow, "id"> & { id: string };

const LIST: ListOptions = { pageSize: 20, pageSizes: [20, 50, 100], sort: { column: "name", direction: "ascending" }, filters: { status: null } }; // the tabs choose «status»
const FILTERS = Object.keys(s.filter) as Filter[];
const searchText = (row: Row) => `${row.name} ${row.phone ?? ""} ${row.class_title ?? ""}`;
const original = (row: Row): StudentRow => ({ ...row, id: Number(row.id) });
// One student can stand under several tabs: active, ending and owing at once.
const filterValue = (row: Row) => FILTERS.filter((name) => MATCH[name](original(row)));

const COLUMNS: DataColumn<Row>[] = [
	{
		id: "name",
		header: s.col.name,
		isRowHeader: true,
		allowsSorting: true,
		cell: (row) => (
			<span className="flex items-center gap-3">
				<PersonAvatar id={Number(row.id)} name={row.name} src={row.avatar ? `/api/admin/students/${row.id}/avatar?v=${row.avatar}` : null} character={row.character} />
				<span className="flex min-w-0 flex-col">
					<span className="truncate font-semibold">{row.name}</span>
					<bdi className="text-xs text-muted" dir="ltr">{row.phone ?? "—"}</bdi>
				</span>
			</span>
		),
	},
	{ id: "class_title", header: s.col.course, allowsSorting: true, cell: (row) => row.class_title ?? (row.kind === "ONLINE" ? s.online : "—") },
	{
		id: "remaining",
		header: s.col.state,
		allowsSorting: true,
		cardSummary: true,
		cell: (row) => {
			const state = stateOf(original(row));
			return <StatusChip size="sm" tone={state.tone} label={state.label} />;
		},
	},
	{
		id: "progress",
		header: s.progress,
		cell: (row) => {
			if (!row.total || row.remaining === null) return "—";
			const used = row.total - row.remaining;
			return <div className="min-w-36"><UsageBar warningAt={101} dangerAt={101} size="compact" label={s.progress} used={used} total={row.total} valueText={fill(s.progressText, { used: formatNumber(used), total: formatNumber(row.total) })} /></div>;
		},
	},
	{ id: "owing", header: s.col.owing, align: "end", allowsSorting: true, cardSummary: true, cell: (row) => (row.owing > 0 ? <span className="font-medium text-danger">{formatToman(row.owing)}</span> : "—") },
];

export function StudentListPage() {
	const [draft, setDraft] = useState<StudentDraft | null>(null);
	const navigate = useNavigate();
	const query = useQuery(studentsQuery(null, ""));
	const list = useListUrlState(LIST);
	const all: Row[] = (query.data?.rows ?? []).map((row) => ({ ...row, id: String(row.id) }));
	const { rows, total } = useLocalList(all, list.params, { searchText, filterValue });
	const count = (name: Filter) => (query.data?.rows ?? []).filter(MATCH[name]).length;
	const open = (id: string) => void navigate({ to: "/students/$id", params: { id } });

	return (
		<div className="flex flex-col gap-5">
			<PageHeader title={s.title} actions={<Button size="sm" onPress={() => setDraft(emptyStudent)}>{t.manage.addStudent}</Button>} />
			{query.data?.rows.length === 0 ? (
				<EmptyState title={s.empty} description={s.emptyHint} action={{ label: t.manage.addStudent, onPress: () => setDraft(emptyStudent) }} />
			) : <ListPage
				list={list}
				label={s.title}
				search={s.search}
				columns={COLUMNS}
				rows={query.data ? rows : undefined}
				total={total}
				isPending={query.isPending}
				isError={query.isError}
				isFetching={query.isFetching}
				refetch={() => query.refetch()}
				tabs={FILTERS.map((name) => ({ id: name, label: s.filter[name], count: count(name) }))}
				emptyTitle={s.none}
				onRowAction={open}
			/>}
			<StudentFormSheet draft={draft} onClose={() => setDraft(null)} onSaved={(id) => open(String(id))} />
		</div>
	);
}
