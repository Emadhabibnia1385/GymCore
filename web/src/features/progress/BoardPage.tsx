import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { type DataColumn, ListPage, PageHeader, StatusChip, UsageBar } from "@nyxon/nasim";
import { type ListOptions, useListUrlState, useLocalList } from "@nyxon/nasim/list";
import { formatNumber } from "@/shared/format";
import { fill, t } from "@/strings";
import { type BoardRow, boardQuery } from "./api";
import { GOAL_TONE } from "./GoalsCard";

const b = t.progress.board;
type Filter = keyof typeof b.filter;
type Row = BoardRow & { id: string };

const MATCH: Record<Filter, (row: BoardRow) => boolean> = {
	all: () => true,
	unread: (row) => row.unread > 0,
	behind: (row) => row.status === "BEHIND" || row.status === "AWAY",
	due: (row) => row.is_due,
	noGoal: (row) => row.status === null,
};
const FILTERS = Object.keys(b.filter) as Filter[];
// No sort of its own: the server puts those who need the coach first.
const LIST: ListOptions = { pageSize: 20, pageSizes: [20, 50, 100], filters: { status: null } };
const signed = (value: number) => `${value > 0 ? "+" : value < 0 ? "−" : ""}${formatNumber(Math.abs(value))}`;

const COLUMNS: DataColumn<Row>[] = [
	{ id: "name", header: b.name, isRowHeader: true, allowsSorting: true, cell: (row) => <span className="font-semibold">{row.name}</span> },
	{ id: "report", header: b.report, cardSummary: true, cell: (row) => <StatusChip size="sm" tone={row.unread ? "info" : row.is_due ? "warning" : "success"} label={row.unread ? b.unread : row.is_due ? b.due : b.fine} /> },
	{ id: "goal", header: b.goal, cell: (row) => <StatusChip size="sm" tone={row.status ? GOAL_TONE[row.status] : "neutral"} label={row.status ? t.progress.goals.status[row.status] : b.noGoal} /> },
	{ id: "percent", header: b.percent, allowsSorting: true, cell: (row) => row.percent === null ? "—" : <div className="min-w-32"><UsageBar warningAt={101} dangerAt={101} size="compact" label={b.percent} used={row.percent} total={100} valueText={fill(t.progress.goals.percent, { n: formatNumber(row.percent) })} /></div> },
	{ id: "weight", header: b.weight, allowsSorting: true, cell: (row) => row.weight === null ? "—" : <span className="tabular-nums">{fill(b.kilo, { n: formatNumber(row.weight) })} {row.weight_change ? <bdi dir="ltr" className="text-muted">{fill(b.change, { n: signed(row.weight_change) })}</bdi> : null}</span> },
	{ id: "last_date", header: b.last, allowsSorting: true, cell: (row) => <span className="tabular-nums">{row.last_date ?? "—"}</span> },
];

/** Every student in training on one screen: whose report waits, and who is falling behind. */
export function BoardPage() {
	const navigate = useNavigate();
	const query = useQuery(boardQuery);
	const list = useListUrlState(LIST);
	const all: Row[] = (query.data ?? []).map((row) => ({ ...row, id: String(row.person_id) }));
	const { rows, total } = useLocalList(all, list.params, { searchText: (row) => row.name, filterValue: (row) => FILTERS.filter((name) => MATCH[name](row)) });
	return (
		<div className="flex flex-col gap-5">
			<PageHeader title={b.title} description={b.hint} />
			<ListPage
				list={list}
				label={b.title}
				search={b.search}
				columns={COLUMNS}
				rows={query.data ? rows : undefined}
				total={total}
				isPending={query.isPending}
				isError={query.isError}
				isFetching={query.isFetching}
				refetch={() => query.refetch()}
				tabs={FILTERS.map((name) => ({ id: name, label: b.filter[name], count: all.filter(MATCH[name]).length }))}
				emptyTitle={b.none}
				onRowAction={(id) => void navigate({ to: "/students/$id", params: { id }, search: { tab: "body" } })}
			/>
		</div>
	);
}
