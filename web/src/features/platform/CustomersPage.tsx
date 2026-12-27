import { useQuery } from "@tanstack/react-query";
import { BottomSheet, Button, EmptyState, ErrorState, PageHeader, PageSkeleton, StatusChip, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { formatNumber } from "@/shared/format";
import { ScrollChips } from "@/shared/ScrollChips";
import { fill, t } from "@/strings";
import { type Customer, customersQuery, type Stage } from "./api";
import { CustomerSheet } from "./CustomerSheet";

const c = t.customers;

const TONE: Record<Stage, "info" | "warning" | "success" | "danger" | "neutral"> = { NEW: "info", TALKING: "warning", TRIAL: "info", CUSTOMER: "success", ENDED: "danger", LOST: "neutral" };
const STAGES = Object.keys(TONE) as Stage[];
const plainDigits = (text: string) => text.replace(/[۰-۹]/g, (d) => String("۰۱۲۳۴۵۶۷۸۹".indexOf(d))).toLowerCase();

/** Everybody the platform is sold to, from the first question to a paying coach. */
export function CustomersPage() {
	const { data, isPending, isError, refetch } = useQuery({ ...customersQuery, refetchInterval: 60_000 });
	const [filter, setFilter] = useState("ALL");
	const [text, setText] = useState("");
	const [open, setOpen] = useState<number | "new" | null>(null);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	const words = plainDigits(text.trim());
	const rows = data.rows.filter((row) => (filter === "ALL" || (filter === "DUE" ? row.is_due : row.stage === filter)) && (!words || plainDigits([row.name, row.phone, row.business, row.city].join(" ")).includes(words)))
		// Whoever waits for a call comes first.
		.sort((a, b) => Number(b.is_due || b.stage === "NEW") - Number(a.is_due || a.stage === "NEW"));
	const count = (test: (row: Customer) => boolean) => formatNumber(data.rows.filter(test).length);
	const shown = typeof open === "number" ? data.rows.find((row) => row.id === open) : undefined;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={c.title} description={c.hint} actions={<Button onPress={() => setOpen("new")}>{c.add}</Button>} />
			{data.rows.length === 0 ? <EmptyState title={c.none} description={c.noneHint} action={{ label: c.add, onPress: () => setOpen("new") }} /> : (
				<>
					<ScrollChips
						label={c.filter}
						value={filter}
						onChange={setFilter}
						options={[
							{ value: "ALL", label: `${c.all} (${formatNumber(data.rows.length)})` },
							{ value: "DUE", label: `${c.due} (${count((row) => row.is_due)})` },
							...STAGES.map((stage) => ({ value: stage, label: `${c.stages[stage]} (${count((row) => row.stage === stage)})` })),
						]}
					/>
					{data.rows.length > 6 ? <TextField label={c.search} value={text} onChange={setText} type="search" /> : null}
					{rows.length === 0 ? <EmptyState title={c.noneFound} /> : (
						<ul className="grid grid-cols-1 gap-3 lg:grid-cols-2">
							{rows.map((row) => <li key={row.id}><Row row={row} onPress={() => setOpen(row.id)} /></li>)}
						</ul>
					)}
				</>
			)}
			<BottomSheet isOpen={open !== null} onOpenChange={(isOpen) => !isOpen && setOpen(null)} title={shown?.name ?? c.add}>
				{open === "new" || shown ? <CustomerSheet key={open} row={shown} options={data} onClose={() => setOpen(null)} /> : null}
			</BottomSheet>
		</div>
	);
}

function Row({ row, onPress }: { row: Customer; onPress: () => void }) {
	return (
		<button type="button" onClick={onPress} className="flex h-full w-full items-start justify-between gap-3 rounded-field border border-border bg-surface p-4 text-start outline-none hover:bg-surface-secondary focus-visible:ring-2 focus-visible:ring-focus">
			<span className="flex min-w-0 flex-col gap-1">
				<span className="truncate font-medium">{row.name}</span>
				<span className="truncate text-sm text-muted">{[row.business, row.city].filter(Boolean).join("، ") || fill(c.since, { date: row.date })}</span>
				{row.follow_up ? <span className={row.is_due ? "text-sm font-medium text-warning" : "text-sm text-muted"}>{fill(c.followUp, { date: row.follow_up })}</span> : null}
			</span>
			<StatusChip size="sm" tone={TONE[row.stage]} label={c.stages[row.stage] ?? row.stage} />
		</button>
	);
}
