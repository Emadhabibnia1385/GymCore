import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { BottomSheet, Button, EmptyState, ErrorState, LtrText, Notice, PageHeader, PageSkeleton, SectionCard, StatCard, TextField } from "@nyxon/nasim";
import { useState } from "react";
import { Appear } from "@/shared/Appear";
import { formatNumber, formatToman } from "@/shared/format";
import { ScrollChips } from "@/shared/ScrollChips";
import { fill, t } from "@/strings";
import { type Overview, overviewQuery, PLATFORM, type PlatformPayment } from "./api";
import { CoachForm } from "./CoachForm";
import { PaymentCheck } from "./PaymentCheck";
import { PlansTab } from "./PlansTab";
import { SettingsTab } from "./SettingsTab";
import { daysText, StandingChip } from "./standing";

const p = t.platform;

/** The owner's morning on one screen: the money waiting, whose time is running out, every coach. */
export function PlatformPage() {
	const { data, isPending, isError, refetch } = useQuery({ ...overviewQuery, refetchInterval: 60_000 });
	const [tab, setTab] = useState("coaches");
	const [adding, setAdding] = useState(false);
	if (isPending) return <PageSkeleton />;
	if (isError) return <ErrorState as="h1" onRetry={() => void refetch()} />;
	return (
		<div className="flex flex-col gap-4">
			<PageHeader title={p.title} description={p.hint} actions={<Button onPress={() => setAdding(true)}>{p.add}</Button>} />
			<ScrollChips label={p.title} value={tab} onChange={setTab} options={[{ value: "coaches", label: p.tabs.coaches }, { value: "plans", label: p.tabs.plans }, { value: "settings", label: p.tabs.settings }]} />
			<Appear id={tab}>
				{tab === "plans" ? <PlansTab /> : tab === "settings" ? <SettingsTab /> : <Coaches data={data} onAdd={() => setAdding(true)} />}
			</Appear>
			<BottomSheet isOpen={adding} onOpenChange={setAdding} title={p.add}>
				{adding ? <CoachForm domain={data.domain} onClose={() => setAdding(false)} /> : null}
			</BottomSheet>
		</div>
	);
}

function Coaches({ data, onAdd }: { data: Overview; onAdd: () => void }) {
	const [text, setText] = useState("");
	const words = text.trim().toLowerCase();
	const rows = data.rows.filter((row) => !words || `${row.name} ${row.host} ${row.phone ?? ""}`.toLowerCase().includes(words));
	return (
		<div className="flex flex-col gap-4">
			{data.ready_to_sell ? null : <Notice tone="warning" title={p.notReady}>{p.notReadyBody}</Notice>}
			{data.waiting.length ? <Waiting rows={data.waiting} /> : null}
			<div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
				<StatCard label={fill(p.income, { month: data.month })} value={formatToman(data.income)} />
				<StatCard label={p.paying} value={formatNumber(data.paying)} />
				<StatCard label={p.trial} value={formatNumber(data.trial)} />
				<StatCard label={p.stopped} value={formatNumber(data.stopped)} />
			</div>
			{data.rows.length === 0 ? (
				<EmptyState title={p.none} description={p.noneHint} action={{ label: p.add, onPress: onAdd }} />
			) : (
				<SectionCard title={p.tabs.coaches} description={data.ending ? fill(p.ending, { n: formatNumber(data.ending) }) : undefined}>
					<div className="flex flex-col gap-4">
						{data.rows.length > 6 ? <TextField label={p.search} value={text} onChange={setText} type="search" /> : null}
						{rows.length === 0 ? <EmptyState title={p.noneFound} /> : (
							<ul className="grid grid-cols-1 gap-3 lg:grid-cols-2">
								{rows.map((row) => (
									<li key={row.id}>
										<Link to="/coaches/$id" params={{ id: String(row.id) }} className="flex h-full items-start justify-between gap-3 rounded-field border border-border p-4 outline-none hover:bg-surface-secondary focus-visible:ring-2 focus-visible:ring-focus">
											<span className="flex min-w-0 flex-col gap-1">
												<span className="truncate font-medium">{row.name}</span>
												<LtrText className="truncate text-sm text-muted">{row.host}</LtrText>
												<span className="text-sm text-muted">{[row.standing.title, daysText(row.standing)].filter(Boolean).join(" · ")}</span>
											</span>
											<StandingChip row={row} />
										</Link>
									</li>
								))}
							</ul>
						)}
					</div>
				</SectionCard>
			)}
		</div>
	);
}

function Waiting({ rows }: { rows: PlatformPayment[] }) {
	const queryClient = useQueryClient();
	const [open, setOpen] = useState<PlatformPayment | null>(null);
	return (
		<SectionCard title={p.waiting} description={p.waitingHint}>
			<ul className="grid grid-cols-1 gap-3 lg:grid-cols-2">
				{rows.map((row) => (
					<li key={row.id} className="flex flex-wrap items-center justify-between gap-3 rounded-field border border-border p-4">
						<span className="flex min-w-0 flex-col">
							<span className="font-medium">{row.coach}</span>
							<span className="text-sm text-muted">{row.title} · {row.date}</span>
							<span className="font-bold tabular-nums">{formatToman(row.amount)}</span>
						</span>
						<Button size="sm" aria-label={`${p.check} ${row.coach}`} onPress={() => setOpen(row)}>{p.check}</Button>
					</li>
				))}
			</ul>
			<BottomSheet isOpen={open !== null} onOpenChange={(isOpen) => !isOpen && setOpen(null)} title={open ? fill(p.checkOf, { name: open.coach }) : ""}>
				{open ? <PaymentCheck key={open.id} row={open} onDone={async () => { await queryClient.invalidateQueries({ queryKey: PLATFORM }); setOpen(null); }} /> : null}
			</BottomSheet>
		</SectionCard>
	);
}
