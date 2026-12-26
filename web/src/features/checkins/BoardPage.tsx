import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button, EmptyState, ErrorState, PageHeader, PageSkeleton } from "@nyxon/nasim";
import { useState } from "react";
import { Appear } from "@/shared/Appear";
import { formatNumber } from "@/shared/format";
import { ScrollChips } from "@/shared/ScrollChips";
import { fill, t } from "@/strings";
import { type Board, boardQuery } from "./api";
import { CheckInItem } from "./CheckInItem";

const c = t.checkin;
type Tab = "waiting" | "missing" | "answered";

export function BoardPage() {
	const [tab, setTab] = useState<Tab>("waiting");
	const { data, isPending, isError, refetch } = useQuery(boardQuery);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	const empty = data.waiting.length + data.answered.length === 0;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={c.title} description={c.hint} />
			{!data.on && empty ? (
				<EmptyState title={c.off} description={c.offHint} action={<Link to="/growth" search={{ tab: "settings" }} className="inline-flex"><Button>{c.turnOn}</Button></Link>} />
			) : (
				<>
					<ScrollChips label={c.title} value={tab} onChange={(value) => setTab(value as Tab)} options={[
						{ value: "waiting", label: fill(c.waiting, { n: formatNumber(data.waiting.length) }) },
						{ value: "missing", label: fill(c.missing, { n: formatNumber(data.missing.length) }) },
						{ value: "answered", label: c.answered },
					]} />
					<Appear id={tab}>{tab === "missing" ? <Missing rows={data.missing} /> : <Items rows={data[tab]} none={tab === "waiting" ? c.waitingNone : c.answeredNone} />}</Appear>
				</>
			)}
		</div>
	);
}

function Items({ rows, none }: { rows: Board["waiting"]; none: string }) {
	if (rows.length === 0) return <EmptyState title={none} />;
	return <ul className="grid grid-cols-1 items-start gap-3 lg:grid-cols-2">{rows.map((row) => <CheckInItem key={row.id} row={row} />)}</ul>;
}

function Missing({ rows }: { rows: Board["missing"] }) {
	if (rows.length === 0) return <EmptyState title={c.missingNone} />;
	return (
		<ul className="grid grid-cols-1 gap-2 lg:grid-cols-2">
			{rows.map((row) => (
				<li key={row.person_id} className="flex min-h-14 items-center justify-between gap-3 rounded-field border border-border bg-surface p-3">
					<Link to="/students/$id" params={{ id: String(row.person_id) }} className="font-medium underline-offset-4 hover:underline">{row.student}</Link>
					{row.phone ? <a href={`tel:${row.phone}`} className="inline-flex min-h-9 items-center rounded-field border border-border px-3 text-sm hover:bg-surface-secondary">{c.noBot}</a> : null}
				</li>
			))}
		</ul>
	);
}
